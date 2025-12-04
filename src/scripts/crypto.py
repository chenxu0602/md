import os, sys
import pandas as pd
from dotenv import load_dotenv
from loguru import logger
import re, argparse, asyncio

from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions, ResponseFormat
from docling.datamodel.pipeline_options import VlmPipelineOptions, smolvlm_picture_description

import pymupdf


from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR  = ROOT_DIR / 'src'


load_dotenv(ROOT_DIR / '.env')


logger.remove()

logger.add(
    sink=sys.stdout,
    format='<green>{time:YYYY-MM-DD HH:mm:ss}</green> | '
           '<level>{level}</level> | '
           '<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | '
           '<level>{message}</level>',
    level='INFO'
)

api_base_url = os.getenv('LLM_BASE_URL')
model_name = os.getenv('LL_MODEL_NAME')
openai_api_key = os.getenv('OPENAI_API_KEY')


vlm_options = ApiVlmOptions(
    url=f'{api_base_url.rstrip("/")}/v1/chat/completions',
    headers={'Authorization': f'Bearer {openai_api_key}'},
    params={'model': model_name, 'max_tokens': 4096, 'temperature': 1},
    timeoutu=360,
    scale=1.3,
    response_format=ResponseFormat.MARKDOWN,
    prompt="""
        Extract the tables and graphs with markdown format. If there is no table, extract the raw information as markdown format.
        No nested formats. If the cell length is over 20 characters, wrap it to multiple lines.
    """
)

pipeline_options = VlmPipelineOptions(
    enable_remote_services=True,
    vlm_options=vlm_options,
)

pipeline_options.do_picture_description = False
pipeline_options.picture_description_options = smolvlm_picture_description

converter = DocumentConverter(
    format_options={
        InputFormat.PDF: PdfFormatOption(
            pipeline_cls=VlmPipeline,
            pipeline_options=pipeline_options,
        ),
    }
)

async def convert_pdf_to_md_async(
    semaphore: asyncio.Semaphore,
    path: Path,
    output_dir: Path,
) -> Path:

    async with semaphore:
        return await asyncio.to_thread(
            convert_pdf_to_md,
            path,
            output_dir,
        )


def convert_pdf_to_md(
    filename: Path,
    output_dir: Path,
) -> Path:

    output_dir.mkdir(parents=True, exist_ok=True)
    output_filename = output_dir / f'{filename.stem}.md'

    try:
        md = converter.convert(source=filename)
    except Exception as e:
        logger.warning(f'Could not parse {filename.stem} using docling because: {e}')

        doc = pymupdf.open(filename)
        texts = []
        for page in doc:
            texts += page.get_text(),

        if len(texts) > 0:
            with open(output_filename, 'w') as f:
                f.write('\n'.join(texts))
    else:
        logger.info(f'Parsed: {output_filename}')
        markdown = md.document.export_to_markdown()
        with open(output_filename, 'w') as f:
            f.write(markdown)

    return output_filename


def main():
    parser = argparse.ArgumentParser(
        description='Generate markdown files from pdf files',
    )
    parser.add_argument(
        '--concurrency',
        type=int,
        default=5,
        help='Num of concurrent tasks',
    )
    parser.add_argument(
        '--input-folder-name',
        type=str,
        default='PDFs',
        help='Input folder name',
    )
    parser.add_argument(
        '--output-folder-name',
        type=str,
        default='MDs',
        help='Output folder name',
    )

    args = parser.parse_args()
    
    INPUT_DIR  = ROOT_DIR / args.input_folder_name
    OUTPUT_DIR = ROOT_DIR / args.output_folder_name

    logger.info(f'Input  folder name: {INPUT_DIR}')
    logger.info(f'Output folder name: {OUTPUT_DIR}')

    sources   = [p.stem for p in INPUT_DIR.glob('*.pdf')]
    existings = [p.stem for p in OUTPUT_DIR.glob('*.md')]

    to_process = set(sources) - set(existings)
    to_process_paths = [INPUT_DIR / f'{stem}.pdf' for stem in to_process]

    semaphore = asyncio.Semaphore(args.concurrency)

    async def gather_jobs(filenames: list[Path]) -> list[Path]:
        tasks = [
            convert_pdf_to_md_async(
                semaphore,
                fname,
                OUTPUT_DIR,
            )
            for fname in filenames
        ]
        return await asyncio.gather(*tasks)

    results = asyncio.run(gather_jobs(to_process_paths))

    logger.info(f'Generated {len(results)} markdown files.')
