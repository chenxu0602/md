The document does not contain any tables or graphs. Here is the extracted information in markdown format:

```
# Advisory
## Enabling Leverage on Prediction Markets
**Kaleb Rasmussen** @kaleb0x · Research Analyst

Thank you to Ananth Vivekanand, Ciamac Moallemi, Mike Kremer, and Tushar Gadagkar for valuable feedback and review.

## Key Insights
- **Leverage in prediction markets is hard** because sudden price movements can instantly wipe out all of a financier’s lent capital. Financiers must pass that risk back to traders by charging them a fair, upfront fee.

- **When a prediction market can instantly resolve to 0 with no liquidation window**, the fair fee a financier should charge exactly offsets the levered upside. This means there is no benefit to the trader from a “leveraged position” vs an unleveraged one.

- **Estimating losses over a position's entire life is possible** but small misspecifications can wildly over or underestimate the fair fee. To avoid this, prediction market platforms should only require the financier to price the losses over a short epoch, and charge the trader a rolling per-epoch fee, similar to perps funding.

- **Losses come from two sources**, gradual price shifts and sudden jumps, with jumps doing most of the damage. Slow declines can cause small slippage but new information that causes instant resolution can lead to larger losses of capital.

- **Prediction market platform design will be crucial to reducing jump risk further.** Building a prediction market platform with an auction to help capture jump arbitrage and rebate it back to financiers and market makers could boost liquidity and lower fees.
```

The document does not contain any tables or graphs. Here is the extracted information in markdown format:

```
# Research Contents

## Background on Prediction Markets
2

## Abstract on the Model
4

## Most Basic Model: Fair Die, Instant Resolution
5
- Implications on Effective Leverage
7

## Real Market: Liquidation as a Price Barrier
7

## Epoch-Based Fair Fee
11
- Epoch Engine Design
11
- Pricing the Epoch-Based Fee
13
- Applying the formula to the real world
15

## Jump Component
16
- What counts as “jump-caused” liquidation?
16
- Probability of a fatal jump in the next epoch
16
- Expected loss size if a fatal jump happens (per YES share)
19

## Creep Component
20
- What counts as “creep-caused” liquidation?
20
- Probability of a creep liquidation in the next epoch
20
- Expected loss size if creep causes liquidation (per YES share)
23
- Folding interior jumps into μ_eff and σ_eff
24
- Choosing a Drift and Volatility
25

## Final Fee Formula Per Epoch
29

## Can Risk be Mitigated?
31
- Auction Design for Jump Rebate
32
- Why this Lowers Fees
33

## Closing Thoughts
34

## Appendix
36
- Variables & Notation
36
- Fair fee over the entire life of the position
41
```

The document does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
# Enabling Leverage on Prediction Markets

Leverage in prediction markets is deceptively hard. Take a market like “Will Trump Fire Powell by the end of the year?”. At any point before resolution, Trump could fire Powell and the NO price could jump from near 1 straight to 0. When that jump hits, there’s no time to liquidate a long NO; the price effectively jumps instantly to its final value. For a financier providing the capital for that leverage, that means an immediate and total loss. This jump risk is one of the reasons why mainstream prediction markets like Polymarket and Kalshi do not offer leverage. But before understanding how leverage could work in prediction markets, it helps to first outline how prediction markets and leverage function at a basic level.

## Background on Prediction Markets

Binary prediction markets, like those on Polymarket, Kalshi, and others, let traders buy and sell contracts tied to whether a future event will happen. A YES contract pays $1 if the event occurs (and $0 otherwise); a NO contract pays $1 if the event does not. In frictionless, risk-neutral settings, the YES price approximates the market-implied probability that the event occurs.

When someone buys a YES share for $0.65, they simply pay that $0.65 to a seller, and will receive $1 if the event resolves in their favor. The system stays solvent because each full set minted (one YES and one NO share) is backed by $1 of collateral locked. On Polymarket, this is implemented through Gnosis' Conditional Token Framework: a trader deposits $1 of collateral to mint one YES and one NO token. They can then sell either or both to other traders at any price. Anyone who later holds one YES and one NO for the same market can merge them back and withdraw $1, helping keep the YES price + NO price ≈ $1.
```

## Polymarket's Conditional Token Framework

### Split

| 1 USDC   | CTF   |
|----------|-------|
| 1 YES    |       |
| 1 NO     |       |

### Merge

| 1 YES   | CTF   |
|---------|-------|
| 1 NO    |       |
| 1 USDC  |       |

```
### Key Information

- A central limit order book (CLOB) matches buy and sell orders, where bids and asks meet.
- Platforms like Polymarket match orders offchain for speed and settle onchain, while others are fully centralized.
- Emerging designs explore fully onchain order books (e.g., HIP-4 proposal).
- Liquidity depends on how quickly market makers can update their quotes as new information arrives.
- Informed traders acting on news before market makers can update quotes leads to adverse selection.
- Prediction markets face thin liquidity and sudden price jumps, making leverage nearly impossible.
- Polymarket and Kalshi aim to encourage liquidity and tighten spreads via incentives.
- Sustainable ways to benefit market makers include implementing cancel-priority ordering.
```

# Prediction Market Leverage Scenarios

| Scenario           | Trader Action                           | Financial Capital Outcome   |
|--------------------|-----------------------------------------|-----------------------------|
| YES Leverage Entry | Trader enters position at 3x leverage   | Trader Collateral           |
|                    |                                         | Financial Capital           |
| YES Wins           | YES Price increases or resolves,        | Profit to Trader            |
|                    | trader profits                          |                             |
| YES Creeps Down    | YES Price creeps down, trader           | Trader stays whole          |
|                    | liquidates financier's stake whole      |                             |
| YES Jumps Down     | YES Price jumps down, trader            | Loss to Trader              |
|                    | liquidated, financier loses all capital | YES Shares                  |
|                    |                                         | Loss to Everyone            |

**Data as of: November 20, 2025** **Source: Messari**

The provided text does not contain any tables or graphs. However, here is the extracted information in markdown format:

### Most Basic Model: Fair Die, Instant Resolution

**Probabilities and Prices**

- Probability of YES: ( p\_0 = \frac{1}{6} \approx 0.1667 )
- Probability of NO: ( 1 - p\_0 = \frac{5}{6} \approx 0.8333 )

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

### Fair Prices

- YES costs ( p\_0 )
- NO costs ( 1 - p\_0 )

### Leverage Setup (3x long YES)

- Units: prices and slippage per YES share; fees are per base share (the base shares come from the capital the trader supplies, i.e., if you have 6 shares at 3x leverage, there are 2 base shares).
- The trader posts ( p\_0 ) cash to buy 1 YES (the base share).
- With Leverage ( L = 3 ) , the position holds ( L = 3 ) YES shares; the financier supplies ( (L - 1) = 2 ) extra YES shares worth of capital, i.e., ( p\_0(L - 1) ) .

### Outcomes at Instant Resolution

- If YES: each YES share instantly jumps from $0.1667 to $1. The 3 shares are worth $3. The trader gets everything except what the financier contributed, their principal on the financed share; so financier PnL = 0.
- If NO: each YES share instantly jumps from $0.1667 to $0. The 3 shares are worth $0. There is no time to liquidate, so the financed share goes to $0; financier PnL = ( -p\_0(L - 1) ) .

### Expected Value Calculation

To account for their risk, the financier should charge the trader an upfront fee ( F ) . To calculate the fair breakeven fee, we set expected value (EV) = 0. The fee should equal the probability of resolving to YES times the expected loss (which is ( -p\_0(L - 1) ) in this case):

- ( EV = 0 = F + p\_0 \cdot 0 + (1 - p\_0) \cdot (-p\_0(L - 1)) )
- This ( F ) is therefore the expected loss of the financed shares when liquidation isn’t possible.

### Example Numbers

- With ( p\_0 = 0.1667 ) , ( 1 - p\_0 = 0.8333 ) , ( L = 3 ) :
    - ( F = 0.1667 \times 0.8333 \times (3 - 1) \approx 0.278 ) fee per base share.

If the trader bought $100 at a ( p\_0 ) of $0.1667, they would have 600 base YES shares ($100 / $0.1667). If they used 3x leverage ( (L = 3) ) , the financier would supply an additional 1,200 YES shares (worth $200) bringing their total YES shares to 1,800 YES shares ($300).

Since ( F ) has units of $/base share, we need to multiply it by the total number of base YES shares to get the total fee the trader will pay:

- ( 0.278 \times 600 = 166.67 ) total fee.

The provided text does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
## Implications on Effective Leverage

Without leverage the trader will have a total cost of:  
`p0`

If the market resolves to YES, they will have a total return on equity of:  
`(1 - p0) / p0`

With leverage the trader will have a total cost of:  
`p0 + F`

If the market resolves to YES, they will have a total return on equity of:  
`(L - (L - 1)p0 - (p0 + F)) / (p0 + F)`  
`= (L(1 - p0) - F) / (p0 + F)`

If we plug in the formula for  
`F = p0(1 - p0)`,  
into the leveraged return:  
`(L(1 - p0) - p0(1 - p0)(L - 1)) / (p0 + p0(1 - p0)(L - 1))`  
`= (1 - p0) / p0`

This result is the same exact return as the unleveraged return, so in expectation under fair pricing the leveraged and unlevered returns on equity are identical. In other words, enabling a leverage multiple for a trader is effectively impossible for prediction markets of instantaneous resolution.

The good news, however, is that very few markets actually function like the hypothetical die example. Prices move before resolution on rumors and news, and a levered long can be liquidated at a lower price before the market ever reaches 0, which enables leverage to be possible again.

This die example just mainly serves as a sanity check on what a “fair” maximum fee looks like. Any fee above  
`F = p0(1 - p0)(L - 1)`  
makes holding a leveraged position strictly worse (in expected return on equity) than just staying unlevered, so a reasonable trader would never accept a higher fee. It also shows that if you price leverage using only the known probabilities and max loss (everything jumps straight to 0 with no liquidation window), you always end up with effectively 1× leverage. As described below, a financier has to incorporate microstructure and path information to generate meaningful leverage for traders.
```

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
# Real Market: Liquidation as a Price Barrier

To find the fair fee for a long YES, we can split the problem into two parts: 
(i) the probability a levered position is liquidated before the market resolves to YES, 
and (ii) the average loss if liquidation occurs.

Multiplying by \( L \) (YES shares per base share), the leverage factor, converts amounts quoted in 
$ / YES share quantities into $ / base share quantities.

Let \( p_t \) be the YES price at time \( t \) and \( p_0 \) be the entry price. Both are in units 
$ / YES share.

Let \( \ell_{ZE} \) ($ / YES share) be the price (an economic, trader has zero-equity trigger) at which 
selling all \( L \) shares exactly repays the financed principal. Any price below \( \ell_{ZE} \) implies 
a financier loss. \( L \ell_{ZE} \) also represents all the capital the financier contributes per base share, 
so \( L \ell_{ZE} = (L - 1) p_0 \).

Let \( \ell \) ($ / YES share) be the price (operational liquidation barrier) for a position where 
\( \ell = \ell_{ZE} + b \), where \( b \geq 0 \) (in $ / YES share) is a financier-chosen buffer fixed at 
origination. When the price drops and first touches (hits) \( \ell \), the engine liquidates the entire 
position at a volume-weighted average execution price \( p_t \).

## First-hit times (for the liquidation trigger & YES boundary):

- \( \tau_e = \inf\{t \geq 0 : p_t \leq \ell\} \): the earliest (first) time the price falls to/below 
the liquidation level.
- \( \tau_1 = \inf\{t \geq 0 : p_t \geq 1\} \): the earliest (first) time the price hits 1 and YES resolves.

If the platform liquidates at the barrier \( \ell \), and \( p_{tr} \geq \ell_{ZE} \), then the financier 
takes no loss. However, fills can be below \( \ell \), and may also fall below \( \ell_{ZE} \) on fast moves, 
leaving the financier with a loss.

## Outcomes:

- If \( \tau_1 < \tau_e \): we reach YES before liquidation → financier is repaid → financier PnL = 0.
- If \( \tau_e < \tau_1 \): we liquidate first. The engine sells all \( L \) shares and uses proceeds to 
repay the financier’s total principal \( (L - 1) p_0 \).
```

# A trader can get liquidated and the market can still resolve to YES

## Comparison of liquidation occurring before resolution (green) and resolution occurring before liquidation (blue) with L = 2

### Data as of: November 20, 2025

### Source: Messari

### Note: This chart is for illustrative purposes only.

<!-- image -->

Graph

## Financier Loss at Liquidation ($ per base share)

The proceeds from the forced sale equal the total shares × the average execution price: ( L p\_T ) .

From earlier, the financier contributes and is owed: ( (L - 1) p\_0 ) .

If ( L p\_T &gt; (L - 1) p\_0 ) , the sale proceeds exceed what's owed, the excess is returned to the trader. This means the financier's loss is floored at 0 and so we bound the loss with this positive part, [ [x]^+ = \max(x, 0) ] .

Then the loss equals the difference between ( L p\_T ) and ( (L - 1) p\_0 ) , with a floor at 0: [ \text{Loss} = \left[ (L - 1) p\_0 - L p\_T \right]\_+ ] .

Since ( L \ell\_{2E} = (L - 1) p\_0 ) , [ \text{Loss} = \left[ L \ell\_{2E} - L p\_T \right] *+ = L \left( \ell* {2E} - p\_T \right)\_+ ] .

## Quick Sanity Checks:

- No/ minimal slippage ( p\_T \geq \ell\_{2E} ) ⇒ Loss = 0 because of positive part
- Worst Case ( p\_T = 0 ) ⇒ Loss = ( L \ell\_{2E} = (L - 1) p\_0 )

## Defining s and g ($ per YES share)

Define slippage relative to the economic trigger, on a $/YES share basis instead of a $/base share. ( s ) is the shortfall below the economic trigger at liquidation, per YES share:

The provided content does not contain any tables, but it includes a graph and some raw information. Here’s the extracted information in markdown format:

### Raw Information

- **s** ≡ ( (\ell\_{XE} - p\_{rE})^+ )
- Define **g** as the expectation (i.e., the average) of the financier's slippage per liquidation event ($/YES share), conditional on liquidating before resolution:
    - **g** ≡ ( E[s \mid \tau\_E &lt; \tau\_1] )
- **g** is the average shortfall when liquidation happens before resolution.
- **Fair Breakeven fee, $ per base share.**
    - **F** = ( L \cdot P(\tau\_E &lt; \tau\_1) \cdot g )The fair breakeven fee **F** ($/base share) should equal the leverage multiple **L** × the probability that liquidation happens before resolution **P(τ\_E &lt; τ\_1)** × the average loss size in those liquidation cases:

### Graph Information

- **Data as of:** November 20, 2025
- **Source:** Messari
- **Note:** This chart is for illustrative purposes only.

### Additional Notes

- This new fee formula is a good baseline but could be developed more. Expanding the terms, ( P(\tau\_E &lt; \tau\_1) ) and **g** , over the entire life of the position gets very complex and requires a financier to forecast the entire path of future inputs that can all shift dramatically as an event approaches or the market gets closer to resolution.
- In principle, it is possible (see our appendix) but small misSpecifications could lead to a wildly over or underestimated fair fee.
- As an example, think of an election market, the risk of jumps could remain relatively low until the week of the election when new information can increase jump risk and volatility. Opening a position.

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
## For financiers, pricing per epoch:
- Limits misspecification risk as you can reprice each epoch, as opposed to pricing risk over the entire life and getting locked into a long-dated upfront fee.
- Enables approximate closed-forms to be possible for the fair fee (given some assumptions; i.e., they break down if epochs are long or the price is very close to the liquidation barrier).

## For traders, pricing per epoch can also be cheaper if you hold the position over short periods of time or close the position early. This is because with per-epoch pricing, you are not preparing for far-out future risk.

## Epoch-Based Fair Fee

### Epoch Engine Design
- Instead of requiring a financier to estimate losses over the entire life of a position, we price risk over a defined epoch of length ψ (epochs can be fixed or shrink near key events depending on the market; i.e. for an election, epochs could start at 1 week and shorten to a few hours on election day).

### Distance to liquidation
- The engine computes a position’s distance to liquidation:
  - \( a \equiv p_t - \ell \) (current YES price minus the operational barrier \( \ell \) in $/YES share).
- We bucket \( a \) into Far, Mid, Near, etc.

### As an example, Near:
- \( a < \$0.02 \)
- Mid: \( \$0.02 \leq a < \$0.05 \)
- Far: \( a \geq \$0.05 \)

> Note, this is just an example, there could be more or less buckets with different ranges.
```

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

### Bucketed Quotes on One Shared Order Book

- **Max notional size funded per position:** ( M\_{max} ) (total YES shares in the position, ( M = L \times ) number of base shares)
- **Max leverage funded:** ( L\_{max} )
- **Min buffer required:** ( b\_{min} )
- **Fees per epoch ($/base share):** ( F^{Far} *{\phi}, F^{Mid}* {\phi}, F^{Near}\_{\phi} )

Shorter distances with small ( a ) (Near buckets) naturally carry higher ( F\_{\phi} ) .

### Trader's Submission for Leverage

- **Requested notional size**
- **Desired leverage** ( L )
- **Chosen buffer** ( b ) (or accept a platform default)
- **Max acceptable per-epoch fee** ( F\_{max} ) per base share (or accept a platform default)

### Matching the Trader to the Best Financier Fee Offer

1. Computes the zero-equity trigger: ( L \ell\_{ZE} = (L - 1) p\_0 )
2. Sets the operational liquidation barrier: ( \ell = \ell\_{ZE} + b )
3. Computes the distance to liquidation: ( a = p\_t - \ell &gt; 0 )
4. Assigns the position to a distance bucket (Far, Mid, Near, etc.) based on ( a ) .

### Matching Criteria for Financiers

1. Filter eligible quotes in the relevant bucket:
    - **Position size** ( M \leq M\_{max} ) (financier’s size cap)
    - **Requested leverage** ( L \leq L\_{max} ) (within financier’s leverage cap)
    - **Buffer** ( b \geq b\_{min} ) (trader is offering at least this buffer)
    - **Bucket fee** ( F^{bucket} *{\phi} \leq F* {max} )

The provided text does not contain any tables or graphs. Instead, it consists of raw information related to trading mechanics, fees, and liquidation processes in prediction markets. Here’s the extracted information in markdown format:

```
### Ranking Fee Quotes
1. Rank by fee within that bucket and select the lowest-fee eligible quote. 
   - If multiple financiers quote the same best fee, the engine can break ties by time priority or pro-rata allocation.

2. Execute the trade:
   - The trader’s margin is used to purchase the base shares and the agreed per-epoch fee is given to the financier.
   - The financier supplies the additional capital to purchase the other shares to reach leverage \( L \).

### Rolling into the Next Epoch
- At the end of each epoch, existing leveraged positions can be automatically rolled into the next epoch using the same logic:
  - Recompute \( a \) at the new \( p_t \), re-bucket the position, filter eligible financier quotes, and match to the best available fee.
  
- The trader’s cash balance gets deducted to pay the next epoch fee. 
  - If the trader has no cash balance to pay the fee, a portion or the entire position may be liquidated to pay the fee or the position may simply not roll over.
  
- If there are no available quotes (e.g., volatility and jump risk are estimated to be high in this epoch and the trader’s position is close to liquidation), then the entire position may be liquidated at the current price.

- Although the epoch length \( \Psi \) is the same for all orders, positions do not all roll over simultaneously. Each position rolls over on its own schedule, based on when it was opened.

- Fees should not be refunded if the position stays open, closes, or liquidates mid-epoch. They compensate the financier for the expected loss over that epoch.

### Who Bears Losses
- If the position is not liquidated in time or a large adverse jump happens that causes a shortfall in the financier’s capital, they bear those losses inside that epoch; it is not socialized.

### Pricing the Epoch-Based Fee
- The fair breakeven fee per base share is the leverage multiple \( \times \) the probability of liquidation within the epoch \( \Psi \) \( \times \) the average loss if that liquidation happens.

\[
F_{\Psi}(p_i; L, b, a) = L \times \mathbb{E} \left[ P(\text{liquidate in } [t, t + \Psi] | p_t, a) \cdot g_{\Psi}(p_i; b, w) \right]
\]

Where \( g_{\Psi}(p_i; b, w) \) is the expected shortfall per YES share conditional on liquidation in \( [t, t + \Psi] \):
\[
g_{\Psi}(p_i; b, w) \equiv \mathbb{E}[s | \text{liquidate in } [t, t + \Psi]]
\]
```

Here's the extracted information in markdown format:

### Text Information

We can break this into two parts. Let's intuitively think of three “time zones” if liquidation occurs:

1. **No-info start.** We begin at the current price ( p\_t ) .
2. **Pre-jump drift.** Price may creep from ( p\_t ) down to some ( p\_{pre-jump} ) as traders reposition on rumors/speculation.
3. **Post-jump move.** A news shock may arrive, instantly moving price from ( p\_{pre-jump} ) to ( p\_{post-jump} ) .

- If ( p\_{pre-jump} \leq \ell ) , the price path already crossed the engine barrier before the jump ⇒ liquidation is creep-caused.
- If ( p\_{pre-jump} &gt; \ell ) , the price path never touched the barrier before the news ⇒ liquidation is jump-caused.

So, inside one epoch, any liquidation is caused either by a fatal jump or by creep (a continuous move that hits ( \ell ) ).

### Graphs

#### Jump Triggered Liquidation: ( p\_{pre-jump} &gt; \ell )

- **No-Information Period**
- **Pre-Jump Period**
- **Post-Jump Period**

#### Creep Triggered Liquidation: ( p\_{pre-jump} \leq \ell )

- **No-Information Period**
- **Pre-Jump Period**
- **Post-Jump Period**

### Data Information

- **Data as of:** November 20, 2025
- **Source:** Messari
- **Note:** This chart is for illustrative purposes only.

The provided text does not contain any tables or graphs. Here’s the extracted raw information in markdown format:

```
From this mix, write the fee as jump part + creep part:

Fψ(pi; L, b, a) = [ L Jψ(pi; a) g_capped_jump (b) + Cψ(pi; a) g_creep (b; μ_eff, σ_eff, w) ]

where:
- Jψ(pi; a) = P(jump-caused liquidation in [t, t + ψ) | pt, a).
- Cψ(pi; a) = P(creep-caused liquidation in [t, t + ψ) | pt, a).
- g_capped_jump and g_creep are the corresponding expected shortfall losses (in $/YES share) conditional on that cause within the epoch. Multiplying by L converts per-base-share fees.

By construction, Jψ and Cψ are exclusive one-epoch probabilities (jump-caused vs creep-caused), so over a short epoch:
P(liquidation in [t, t + ψ)) ≈ Jψ(pi; a) + Cψ(pi; a)

Applying the formula to the real world

The above formula only finds the breakeven point to cover the expected losses to the financier. In the risk-averse real world, a financier would also demand a return on the capital they supply, consisting of a risk-free rate and their specific risk premium. We can modify the formula to account for this.

Fψ(pi; L, b, a) = [ L Jψ(pi; a) g_capped_jump (b) + Cψ(pi; a) g_creep (b; μ_eff, σ_eff, w) ] + capital charge × ψ

Where the capital charge should be the financier's provided capital × the risk-free rate and risk premium of the financier × the epoch time. This gives us this formula we can apply to the real world.

Fψ(pi; L, b, a) = [ L Jψ(pi; a) g_capped_jump (b) + Cψ(pi; a) g_creep (b; μ_eff, σ_eff, w) ] + (L - 1) p0 (r_f + ρ) ψ

Of note, the capital charge is linearized for small ψ, but you could use (L - 1) p0 (e^(r_f + ρ)ψ - 1) if you want the exact compounding. However, it's negligible for short epochs.

The next step is to compute these parameters. Within each epoch [t, t + ψ) we can treat κ↑, κ↓, μ↑, μ↓, μ_eff, σ_eff and a as frozen constants and calibrated at the epoch start. Now let's compute the jump components of the above equation.
```

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
# Jump Component

## What counts as “jump-caused” liquidation?
Inside a single epoch \([t, t + \psi)\), a fatal down-jump is any sudden move that crosses the operational liquidation barrier \(\ell\) before the price path would have hit it by slow drift. 

Let’s recall the distance to liquidation at match time as:
\[ a \equiv p_t - \ell, \quad a > 0. \]

Let \(R\) denote the downward jump size in price space (units: $/YES share). A jump is fatal if \(R \geq a\).

Non-resolving, interior jumps with \(R < a\) just move the price around inside \((\ell, 1)\). We will fold those into the background effective drift/volatility for creep. Only fatal jumps are counted in the jump slice below.

## Probability of a fatal jump in the next epoch
Within one epoch \([t, t + \psi)\), let’s assume:

### Independence:
Arrivals and magnitudes are independent, and independent of the Brownian motion driving the diffusion.

### Arrivals:
Down-jumps arrive as a Poisson process with rate \(\kappa\). The waiting times between jumps are exponential.

### Magnitudes (size):
The down-jump magnitude \(R \equiv -Z_l > 0\) has an exponential tail (the negative side of a Laplace/double-exponential jump size).
\[ P(R \leq x) = e^{-n \cdot x}, \quad x \geq 0. \]

So the overshoot is memoryless (meaning the past doesn’t change the odds of what happens next):
\[ R - a | R \geq a \sim Exp(n_-). \]

This is the negative tail of a Laplace (double-exponential) jump size law, commonly used in Kou jump-diffusion models for option pricing. We adopt it for analytical tractability and clean epoch-based fair fee formulas.

## Practical caveat:
In application, the double-exponential distribution is a convenient baseline but it may not be the best fit for all market types. For some markets, the tail may be much fatter (possibly closer to log-normal or power-law). For “happen-before-deadline” markets like “Will a M6+ earthquake occur in California”.
```

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
### Key Concepts

- **Fatal Jump Intensity**:
  - \(\kappa_{fatal}(a) = \kappa_l P(R \ge a) = \kappa_l e^{-\eta \cdot a}\)

- **Marginal Jump Probability**:
  - For a Poisson process with constant rate \(\kappa_{fatal}(a)\):
    - \(J^{marg}_{\psi}(a) = P(fatal \, jump \, in \, [t, t + \psi)) = 1 - P\{0 \, events\} = 1 - e^{-\kappa_{fatal}(a) \cdot \psi}\)

- **Exclusive Jump Probability**:
  - \(J^{marg}_{\psi}(a) = 1 - e^{-\kappa_{fatal}(a) \cdot \psi}\)

- **Approximation for Short Epochs**:
  - \(J_{\psi}(p_i; a) = J^{marg}_{\psi}(a)(1 - C^{marg}_{\psi}(p_i; a))\)

### Notes
- The model is theoretical and may depend on data availability.
- Small mis-specifications of \(\eta\) can significantly affect jump loss.
- The framework is a proof-of-concept.
```

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
# Race between creep, YES jumps, and fatal down-jumps.

Over one epoch \([t, t + \psi)\), let:

- **Creep clock**: Let \(\tau_c\) be the first time the price path hits the liquidation barrier \(\ell\) continuously (i.e., without a jump). Write
  \[
  C^{marg}_{\psi}(p_i; a) \equiv P(\tau_c \leq \psi)
  \]
  for the marginal probability that creep alone (no fatal jump, no YES jump) hits the barrier within the next epoch of length \(\psi\). We will model and compute \(C^{marg}_{\psi}\) later in the Creep section.

- **Fatal Jump clock**: down-jumps that cross the liquidation barrier \(\kappa_{fatal}(a)\)

- **YES Jump clock**: up-jumps that resolve directly to 1 \(\kappa_{YES}(p_t)\)

Total boundary crossing jumps:
\[
\kappa_{tot}(p_i; a) = \kappa_{fatal}(a) + \kappa_{YES}(p_t),
\]
where
\[
\kappa_{fatal}(a) = \kappa_l e^{-\eta_n-a},
\]
and
\[
\kappa_{YES}(p_t) = \kappa_t e^{-\eta_t A_t}.
\]

Now, split all paths over \([0, \psi)\) into:

1. **Nothing happens by \(\psi\)**: no barriers hit by jump or creep:
   \[
   P(nothing) = e^{-\kappa_{tot}(p_i; \psi)}\left(1 - C^{marg}_{\psi}(p_i; \mu_{eff}, \sigma_{eff})\right).
   \]

2. **Creep hit first by \(\psi\)**: probability \(C^{race}_{\psi}(p_i; a)\).

3. **Some jump first by \(\psi\)**: this is exactly
   \[
   H^{race, any}_{\psi}(p_i; a) = P(a \text{ jump beats creep and happens before } \psi).
   \]

These are disjoint and exhaustive, so
\[
1 = P(nothing)(p_i; a) + C^{race}_{\psi}(p_i; a) + H^{race, any}_{\psi}(p_i; a).
\]

Solving for \(H^{race, any}_{\psi}(p_i; a)\) and substituting, we get:
\[
H^{race, any}_{\psi}(p_i; a) = 1 - e^{-\kappa_{tot}(p_i; \psi)}\left(1 - C^{marg}_{\psi}(p_i; a; \mu_{eff}, \sigma_{eff})\right) - C^{race}_{\psi}(p_i; a).
\]
```

### Jump Probability Formula

[ J\_\psi(p\_i; a) = \frac{J^{race,any} *\psi}{H^{race,any}* \psi} \cdot \frac{\kappa\_{fatal}(a)}{k\_{tot}(p\_i; a)} \cdot \left(1 - e^{-k\_{tot}(p\_i; a)}\right) \cdot \left(1 - C^{max} *\psi(p\_i; a; \mu* {eff}, \sigma\_{eff})\right) - C^{race}\_\psi(p\_i; a) ]

### Expected Loss Size if a Fatal Jump Happens (per YES share)

Let ( b \geq 0 ) be the buffer so that ( \ell = \ell\_{ZE} + b ) . On a fatal jump ( R \geq a ) , let’s define the overshoot beyond the barrier as:

[ X \sim R - a ]

By the exponential tail / memoryless overshoot, ( X \sim Exp(\eta^{-}) ) .

Conditional on a fatal jump, the post-jump price is the operational liquidation barrier minus an exponential overshoot ( p\_{post} = \ell - X ) . If we ignore the price floor at 0, the financier’s per YES share shortfall relative to the zero-equity line is:

[ (\ell\_{ZE} - p\_{post}) *{+} = (\ell* {ZE} - (\ell - X)) *{+} = (X - b)* {+} ]

So the (uncapped) expected jump shortfall is:

[ g\_{jump} \equiv \mathbb{E}[(X - b) *{+}] = \int* {b}^{\infty} (x - b) \eta e^{-\eta - x} dx = \frac{e^{-\eta - b}}{\eta^{-}} ]

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
### Capped Expectation

The capped expectation for the realized shortfall per YES share is given by:

\[ 
g^{\text{capped}}_{\text{jump}}(b) = \mathbb{E} \left[ \min\{(X - b)_{+}, \ell Z\} \right] = \int_{0}^{\ell Z} e^{-\eta - (b+y)} dy = \frac{e^{-\eta - b} (1 - e^{-\eta - \ell Z})}{\eta} 
\]

### Section Summary

If a sudden down-jump pushes the price past your liquidation line, the loss comes from how far it overshoots that line before you can sell. We assume these overshoots follow a simple "memoryless" pattern, which implies that adding more buffer \( b \) cuts the average loss exponentially. Because the price can't go below zero, any loss is capped at the financier's contributed amount per YES share (the zero-equity level).

### Creep Component

#### What counts as “creep-caused” liquidation?

Creep causes liquidation when price drifts/wiggles to the operational barrier \( \ell = \ell Z + b \) without a fatal jump. Recall the distance to liquidation at match time \( a \equiv p_t - \ell, \, a > 0 \).

### Probability of a Creep Liquidation in the Next Epoch

Over a single epoch, we can approximate the distance to liquidation \( D_u \) as an Arithmetic Brownian Motion (ABM).

It should be noted that ABM is unbounded, meaning that the price can move anywhere in between \( (-\infty, \infty) \), whereas bounded models like Wright-Fisher keep the price in \( (0, 1) \). But over a short window and for the first time the price hits the liquidation line \( \ell \), that difference is negligible, and ABM yields clean, closed-form first-hit formulas for probability and loss of creep. If \( a \) is tiny or the epoch is long, a bounded-diffusion model would likely be safer.

We use \( u \) as the epoch’s local clock (the epoch starts at some time \( t \) to avoid clashing with the global \( t \) in \( p_t \) and \( \kappa \)). Within one epoch \( [t, t + \psi) \), approximate the distance to liquidation \( D_u \) by an ABM with constant \( \mu_{\text{eff}} \) and \( \sigma_{\text{eff}} > 0 \):

\[ 
D_u = a + \mu_{\text{eff}} u + \sigma_{\text{eff}} W_u, \, u \in [0, \psi], \, W_0 = 0 
\]

We can use the reflection principle to find the creep probability. Let’s consider two disjoint sets of price paths over the interval \( [0, \psi] \).
```

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
1. **Paths that end below the operational liquidation barrier by time** \( \psi (D_\psi \leq 0) \). These paths have crossed the barrier so count them directly as such:
   \[
   P(D_\psi \leq 0) = P(\sigma_{\text{eff}} W_\psi \leq -a - \mu_{\text{eff}}) = \Phi\left(\frac{-a - \mu_{\text{eff}}}{\sigma_{\text{eff}} \sqrt{\psi}}\right)
   \]

2. **Paths that finish above the operational liquidation barrier but dipped below it at some point before**. By the reflection principle, each such path has a "mirror" path that ends well below the barrier. Because there’s drift, this mirroring changes the probability by a factor of:
   \[
   \exp\left(-\frac{2\mu_{\text{eff}} a}{\sigma_{\text{eff}}^2}\right) \Phi\left(\frac{-a + \mu_{\text{eff}}}{\sigma_{\text{eff}} \sqrt{\psi}}\right)
   \]
   The contribution from these paths is:
   \[
   \exp\left(-\frac{2\mu_{\text{eff}} a}{\sigma_{\text{eff}}^2}\right) P(\sigma_{\text{eff}} W_\psi \leq -a + \mu_{\text{eff}}) = \exp\left(-\frac{2\mu_{\text{eff}} a}{\sigma_{\text{eff}}^2}\right) \Phi\left(\frac{-a + \mu_{\text{eff}}}{\sigma_{\text{eff}} \sqrt{\psi}}\right)
   \]

Putting it together, the probability that \( D_\nu \) hits 0 at least once in the next \( \psi \) (i.e., creep-liquidation) is:
\[
C_{\text{marc} \, \psi}(p_t; a) = \Phi\left(\frac{-a - \mu_{\text{eff}}}{\sigma_{\text{eff}} \sqrt{\psi}}\right) + \exp\left(-\frac{2\mu_{\text{eff}} a}{\sigma_{\text{eff}}^2}\right) \Phi\left(\frac{-a + \mu_{\text{eff}}}{\sigma_{\text{eff}} \sqrt{\psi}}\right)
\]
where \( \Phi \) is the cumulative distribution function (CDF) of the normal distribution.

This expression serves as an approximation to the true bounded price process. If \( a \) is tiny or \( \psi \) long, it would be better to use a bounded diffusion (e.g., Wright-Fisher) or a Monte Carlo simulation.

### Exclusive Creep Probability
Recall, over one epoch \([t, t + \psi)\), let:
- **Creep clock**: creep first-hit time
  \[
  \tau_c = \inf\{u \, | \, D_u \leq 0\}
  \]
  for the ABM distance
  \[
  D_u = a + \mu_{\text{eff}} u + \sigma_{\text{eff}} W_u, \quad u \in [0, \psi], \quad W_0 = 0
  \]

- **Fatal Jump clock**: down-jumps that cross the liquidation barrier
  \[
  \kappa_{\text{fatal}}(a)
  \]

- **YES Jump clock**: up-jumps that resolve directly to 1
  \[
  \kappa_{\text{YES}}(p_t)
  \]

Total boundary crossing jumps:
\[
\kappa(p_t; a) = \kappa_{\text{fatal}}(a) + \kappa_{\text{YES}}(p_t)
\]
```

The provided text does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
Here \( C^{\text{marg}}_u (p_i; a) = P(\tau_c \leq u) \) under the no-jump ABM, so \( \partial_u C^{\text{marg}}_u \) is the density of \( \tau_c \). For creep to win, you need:
- Creep hits in \([u, u + du]\) over the density \( \left( \partial_u C^{\text{marg}}_u \right) \) of the no-jump creep-hitting probability by time \( u \).
- No jump of any type before \( u \), which means we need to factor out \( e^{-\kappa(p_i; a) u} \).

This gives us:
\[
C^{\text{race}}_\psi = \int_0^{\psi} \partial_u C^{\text{marg}}_u e^{-\kappa(p_i; a) u} du = E\left[e^{-\kappa(p_i; a) \tau_c}; \tau_c \leq \psi \right],
\]
where \( \tau_c \) is the first-hit time for \( D_u = \alpha + \mu_{\text{eff}} u + \sigma_{\text{eff}} W_u \). This is a truncated Laplace transform of \( \tau_c \).

Let's use a standard shortcut to absorb the exponential factor into a new drift \( \mu' \) such that
\[
\frac{\mu^2 - \mu_{\text{eff}}^2}{2\sigma_{\text{eff}}^2} = \kappa(p_i; a) \Rightarrow \mu'(p_i; a) = \sqrt{(p_i)^2 + 2\sigma^2(p_i)\kappa(p_i; a)}.
\]

Now let's consider an alternative “tilted” model under a new probability measure \( Q \) in which \( D_u \) has drift \( \mu' \) instead of \( \mu_{\text{eff}} \), but the same volatility \( \sigma_{\text{eff}} \). Using a standard Girsanov change-of-measure argument, we can show that at the hitting time \( \tau_c \):
\[
e^{-\kappa(p_i; a) \tau_c} = \exp\left(\frac{a(\mu' - \mu_{\text{eff}})}{\sigma_{\text{eff}}^2}\right) \Lambda_{\tau_c},
\]
where \( \Lambda_{\tau_c} \) is the Radon–Nikodym factor (the density \( dQ/dP \)) evaluated at \( \tau_c \). Plugging into this expectation and switching from \( P \) to \( Q \) gives:
\[
C^{\text{race}}_\psi = E_P\left[e^{-\kappa(p_i; a) \tau_c} I_{\{\tau_c \leq \psi\}}\right]
= \exp\left(\frac{a(\mu' - \mu_{\text{eff}})}{\sigma_{\text{eff}}^2}\right) E_P\left[\Lambda_{\tau_c} I_{\{\tau_c \leq \psi\}}\right]
= \exp\left(\frac{a(\mu' - \mu_{\text{eff}})}{\sigma_{\text{eff}}^2}\right) Q(\tau_c \leq \psi),
\]
and under \( Q \), \( D_u \) is just an ABM with drift \( \mu' \) and volatility \( \sigma_{\text{eff}} \), so
\[
Q(\tau_c \leq \psi) = C^{\text{marg}}(p_i; a; \mu'; \sigma_{\text{eff}}).
\]
```

The provided content does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
This gives us the closed form:

Cψ(pt; a) = C^race_ψ(pt; a) = exp( (a μ[μ(pt; a) - μ_eff(pt)]) / σ_eff(pt)^2 ) C^mars_ψ(pt; a; μ(pt; a), σ_eff(pt))

Section Summary:
Even without big news, the price can slowly drift down and touch the liquidation line during the short epoch. We approximate that short-window drift with a simple random-walk model to get a closed-form probability of being liquidated by “creep.” This is most reliable for short epochs and when the distance to the liquidation line a is not tiny. Closer to the line (small a), more negative drift μ_eff, or higher volatility σ_eff all raise the one-epoch creep risk.

Expected loss size if creep causes liquidation (per YES share)
Let’s assume continuous monitoring, meaning the liquidation engine is watching the price path at all times. When the price first hits the operational liquidation barrier ℓ, the engine triggers immediately but actual execution happens after a small reaction window w (latency between trigger and execution).

Over that window, the price change is modeled as a normal distribution with drift and volatility over the reaction window time:

Δp ∼ N(μ_eff w, σ_eff^2 w), 
Y ≡ -Δp ∼ N(m_w, σ^2_v), 
m_w = -μ_eff w, σ_w = σ_eff√w.

Execution occurs near p_tr+w ≈ ℓ + Δp. The financier's shortfall relative to the zero-equity line is:

(ℓZE - p_tr+w)+ = (ℓXE - (ℓ + Δp))_+ = (Y - b)+, 
b ≡ ℓ - ℓZE ≥ 0.

For convenience define:

m_w ≡ -μ_eff w, 
σ_w ≡ σ_eff√w.

With this shorthand, the expected creep shortfall per YES share (conditional on creep) is the one-sided normal mean:

g_creep(b; μ_eff, σ_eff, w) = E[(Y - b)+] = σ_w φ(d_w) + (m_w - b)[1 - Φ(d_w)]
```

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
### Key Concepts

- **Normal Tail**: The normal tail beyond \( \ell_{ZE} \) is negligible but can be capped.
- **Parameters**:
  - Larger buffer \( b \) and faster systems (smaller \( w \)) reduce overshoot.
  - Higher \( \sigma_{eff} \) or more negative \( \mu_{eff} \) increase it.
  - \( \sigma_{creep} \) depends on the reaction window \( w \), not on epoch length \( \psi \).

### Jump Rates

- **Up Jumps**:
  - \( Z_t > 0 \), with \( P(Z_t \geq x) = e^{-n^+_t x}, x \geq 0 \).
  
- **Down Jumps**:
  - \( Z_t < 0 \). Let \( R = a - Z_t > 0 \) with \( P(R \geq x) = e^{-n^-_t x}, x \geq 0 \).

### Interior Jumps

- **Conditions**:
  - For interior up-jumps: \( 0 < Z_t < A_t \) (they stay below 1).
  - For interior down-jumps: \( \ell - p_t < Z_t < 0 \) (they stay above \( \ell \)).

### Interior Arrival Rates

- **Formulas**:
  - \( \kappa^{\text{int}}_t = \kappa^+_t (1 - e^{-n^+_t A_t}) \)
  - \( \kappa^{\text{int}}_t = \kappa^-_t (1 - e^{-n^-_t A_t}) \)

### Effective Drift and Variance

- **Effective Drift**:
  - \( \mu_{left}(p_t) = \mu_{base}(p_t) + \kappa^{\text{int}}_t E[Z_t | 0 < Z_t < A_t] + \kappa^{\text{int}}_t E[Z_l | -A_t < Z_l < 0] \)

- **Effective Variance**:
  - \( \sigma^2_{eff}(p_t) = \sigma^2_{base}(p_t) + \kappa^{\text{int}}_t E[Z^2_t | 0 < Z_t < A_t] + \kappa^{\text{int}}_l E[Z^2_l | -A_t < Z_l < 0] \)
```

The provided text does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
## Truncated Exponential Plug-ins

For \( Z \sim \text{Exp}(\eta), n > 0, \) and \( A > 0 \), the mean and mean-square of an exponential conditioned on \( Z < A \) are:

### Mean
\[
E[Z | Z < A] = \frac{\int_0^A z \eta e^{-\eta z} dz}{P(Z < A)} = \frac{A e^{-\eta A}}{1 - e^{-\eta A}} = \frac{1}{\eta} \left( 1 - e^{-\eta A} \right)
\]

### Mean-Square
\[
E[Z^2 | Z < A] = \frac{\int_0^A z^2 \eta e^{-\eta z} dz}{P(Z < A)} = \frac{2 e^{-\eta A} (A^2 + \frac{2}{\eta})}{1 - e^{-\eta A}}
\]

For down-interior use \( R = -Z_L \sim \text{Exp}(\eta) \) on \( (0, A_L) \) and flip sign for the first moment:
\[
E[Z_L | A_L < Z_L < 0] = -E[R | R < A_L], \quad E[Z_L^2 | \cdots] = E[E[R^2 | R < A_L]]
\]

These formulas simply say once you pick a baseline drift/volatility \( (\mu_{\text{base}}, \sigma_{\text{base}}) \) and a jump law \( (\kappa_f, \kappa_u, \eta_+, \eta_-) \), you can compute \( \mu_{\text{eff}} \) and \( \sigma_{\text{eff}} \) as an approximation that treats the interior (non-resolving) jumps as diffusive noise over the epoch.

## Choosing a Drift and Volatility

In the epoch fee, what we actually need are the effective drift and volatility \( \mu_{\text{eff}}(p_t) \) and \( \sigma_{\text{eff}}(p_t) \) over a short horizon \( \psi \). In practice, a financier would most likely estimate these from data (resolved markets) or stress scenarios. In this section, we give a risk-neutral "anchor" for \( \mu_{\text{eff}} \) under a specified jump structure, and then list a few simple parametric forms for \( \mu_{\text{base}} \) and \( \sigma_{\text{base}} \) that can be calibrated empirically for short epochs.

### Martingale Approach to Drift

In frictionless, risk-neutral settings, the YES price \( p_t \) equals the market-implied probability of the event so the price process should be a martingale under the risk-neutral measure. In other words, the current price should equal the expectation of all possible future price paths given all the information you have up to time \( t \):
\[
p_t = E[pr | \mathcal{F}_t]
\]

Up until now, we’ve treated diffusion and jumps separately. To see how the total drift is affected by the jump structure, model the full local dynamics as:
\[
dp_t = \mu_{\text{base}}(p_t, t) dt + \sigma_{\text{base}}(p_t, t) dW_t + dJ_t^{\text{jump}} + (1 - p_t) dN_t^{\text{YES}} - p_t dN_t^{\text{NO}}
\]
```

The provided content does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
where:
- μbase, σbase: the “pure” diffusion drift/volatility
- Jnr_t: compound Poisson of non-resolving jumps (up/down but staying inside (0, 1)).
- NYES_t is a Poisson process with intensity κYES(pt, t): a jump to 1 (YES resolves) with jump size from Δp = 1 - p.
- NNO_t is a Poisson process with intensity κNO(pt, t): a jump to 0 (NO resolves) with jump size Δp = -p.

Staying consistent with the Laplace tails above, we get:
- κYES(pt, t) = κf(pt, t) P(Zt ≥ 1 - p) = κf(pt, t) e^(-ηh(1-p)),
- κNO(pt, t) = κl(pt, t) P(R ≥ p) = κl(pt, t) e^(-ηn-p).

Here κYES and κNO are resolution hazards to 1 and 0, respectively; κfatal in the fee section is instead the hazard for crossing the liquidation barrier ℓ. They are related but play different roles.

Folding in interest jumps as in the above section, we can rewrite it as:
dp_t = μeff(pt, t) dt + σeff(pt, t) dW_t + (1 - pt) dNYES_t - pt dNNO_t.

For a martingale, we need:
E[dp_t | Ft] = 0.

Compute E[dp_t | Ft] term by term:
1. Drift part:
   E[μeff(dt) | Ft] = μeff(pt, t) dt.
   
2. Brownian noise:
   E[σeff dW_t | Ft] = 0.
   
3. YES-resolving jump part:
   E[(1 - pt) dNYES_t | Ft] = (1 - pt) κYES(pt, t) dt.
   
4. NO-resolving jump part:
   E[-pt dNNO_t | Ft] = -pt κNO(pt, t) dt.
```

The provided text does not contain any tables or graphs. Here’s the extracted raw information in markdown format:

```
### Expected Value Calculation
\[
E[dp_t | \mathcal{F}_t] = \left( \mu_{eff}(p_t, t) + \kappa_{YES}(p_t, t)(1 - p_t) - \kappa_{NO}(p_t, t)p_t \right) dt.
\]

### Martingale Condition
For \( p_t \) to be a martingale, this must be zero:
\[
\mu_{eff}(p_t, t) + \kappa_{YES}(p_t, t)(1 - p_t) - \kappa_{NO}(p_t, t)p_t = 0.
\]

### Solving for \( \mu_{eff} \)
\[
\mu_{eff}(p_t, t) = -\kappa_{YES}(p_t, t)(1 - p_t) + \kappa_{NO}(p_t, t)p.
\]

### Alternative Decomposition
Using the earlier decomposition of \( \mu_{eff} \) in terms of \( \mu_{base} \) and interior jumps:
\[
[\mu_{base}(p_t, t) E[Z_t | 0 < Z_t < A_t] - \kappa_{YES}(p_t, t) E[Z_t | -A_t < Z_t < 0]].
\]

### Practical Considerations
In practice, you may or may not want to enforce this strictly for a couple reasons. \( \kappa_{YES} \) and \( \kappa_{NO} \) could be difficult to estimate or there may be risk premia (risk-averse) or structural biases that can break the martingale condition.

### Other Approaches to Drift
For short epochs, financiers could be more comfortable with empirically calibrating drift based on resolved markets. A convenient way to do this is to choose a simple parametric form for \( \mu_{base}(p_t) \), fit its parameters on historical data for a given market type, and then obtain \( \mu_{eff} \) by adding interior jumps.

### Driftless Model
1. Driftless
\[
\mu_{base}(p_t) = 0.
\]
This model fits best with contentious elections/awards with no systematic drift.

### Special Case
There is a special case when the effective drift is zero:
\[
\mu_{eff} = 0,
\]
the creep probability \( C_\phi \) depends only on distance \( a \) and volatility \( \sigma_{eff} \):
\[
C_\phi = f(a, \sigma_{eff}).
\]
```

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
## 2. Selection Drift

- **Formula**: 
  \[
  \mu_{base}(p_t) = \alpha p_t(1 - p_t)
  \]
- **Parameters**:
  - \(\alpha\) has units \(1/\text{time}\) and represents the strength of the push to YES (\(\alpha > 0\) pushes \(P\) upward toward 1) or NO (\(\alpha < 0\) pushes \(P\) downward toward 0).
- **Model Fit**: 
  This model fits best when there’s a steady push toward YES like “Will this product launch happen?”

## 3. Time-Decay

- **Formula**: 
  \[
  \mu_{base}(p_t) = -\beta (1 - p_t)
  \]
- **Parameters**:
  - \(\beta\) has units \(1/\text{time}\) and represents the strength of the push to 0. If the YES event arrives with constant hazard \(\beta > 0\) before a fixed deadline \(T\):
  \[
  p_t = 1 - e^{-\beta H} \Rightarrow \beta = -\frac{1}{H} \ln(1 - p_t)
  \]
- **Within a Single Epoch**:
  \[
  \mu_{base}(p_t; \beta(t)) = -\beta(t) (1 - p_t)
  \]
- **Model Fit**: 
  This model fits best with “happen-before-deadline” markets like “Will a M6+ earthquake occur in California by the end of 2025?” or “Will Trump fire Powell by the end of 2025?”.

## 4. Mean-Reversion

- **Formula**: 
  \[
  \mu_{base}(p_t) = -\theta(p_t - \bar{p}), \quad \theta > 0
  \]
- **Parameters**:
  - \(\theta\) has units \(1/\text{time}\) and represents the strength of the push to the fundamental price \(\bar{p} \in [0, 1]\). 
  - If \(p_t > \bar{p}\) and you're long YES, drift is downward (larger creep risk); if \(p_t < \bar{p}\), drift is upward (lower creep risk).
- **Model Fit**: 
  This model fits best when beliefs are somewhat anchored and mean-revert toward \(\bar{p}\), a contentious election like “Will Trump win the 2024 election?” months before the poll may mean revert to $0.5.
```

The provided content does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
## Many markets can be modeled as a mix (e.g., using both selection and time-decay).

### Gaussian Scoring Approach to Volatility
For volatility, one approach that could work well for sport or election markets is a Gaussian Scoring model. Under this approach, we assume the continuous drift of the price is 0 (i.e. \( \mu_{base} = 0 \)) and obtain a volatility of:

\[
\sigma_{GS}(p_t, T, t) = \frac{\phi^{-1}(p_t)}{\sqrt{T - t}},
\]

where \( \phi \) is the standard normal probability density function (PDF), and \( \Phi^{-1} \) is the inverse standard normal cumulative distribution function (CDF).

We can then fold in interior jumps to \( \sigma^2_{eff}(p_t) \), or if you use a different jump law, treat all discontinuous moves explicitly in the jump part (not in \( \sigma_{eff} \)) and use:

\[
\sigma^2_{eff}(p_t) = \sigma^2_{GS}(p_t, T, t).
\]

### Wright-Fisher Approach to Volatility
For markets where you want a simpler, bounded diffusion independent of \( T - t \), the Wright-Fisher baseline 

\[
\sigma^2_{base}(p_t) = \sigma^2_{W-F} p_t(1 - p_t)
\]

could also work. In practice, \( \sigma_{W-F} \) would be empirically calibrated from resolved markets.

### Final Fee Formula Per Epoch
Combining everything together under the jump–diffusion assumptions above, the expanded formula (see Desmos here) becomes:

\[
F_\phi(p_t; L, b, a) = L \cdot J_\phi(p_t; a) \text{ capped }(b) + C_\phi(p_t; a) g_{creep}(b; \mu_{eff}, \sigma_{eff}, w) + (L - 1) p_0 (r_\phi + \rho) \psi
\]

#### Where:
- **Distance & barriers**:
  - \( a \equiv p_t - \ell > 0, \)
  - \( \ell = \ell_{XE} + b, b \geq 0, L\ell_{XE} = (L - 1)p_0. \)

- **Jump probability**:
  - \( J_\phi(p_t; a) = J_{race \phi}(p_t; a) = \frac{\kappa_{total}(a)}{\kappa_{tot}(p_t; a)} \left(1 - e^{-\kappa(p_t)\psi}\right) \left(1 - C_{max \phi}(p_t; a; \mu_{eff}, \sigma_{eff})\right) - C_{trace \phi}(p_t; a). \)
```

The provided content does not contain any tables or graphs. Here is the raw information extracted in markdown format:

```
### Jump Loss ($ per YES share), capped at price floor.
$$
g_{\text{capped jump}}(b) = \frac{e^{-\eta - b(1 - e^{-\eta - \zeta_E})}}{\eta -}.
$$

### Creep Probability.
$$
C_{\psi}(p_t; a) = C_{\text{race} \, \psi}(p_t; a) = \exp\left(\frac{a[\mu(p_t; a) - \mu_{\text{left}}(p_t)]}{\sigma_{\text{eff}}(p_t)^2}\right) C_{\text{marg} \, \psi}(p_t; a; \mu(p_t; a), \sigma_{\text{eff}}(p_t)).
$$

$$
C_{\text{marg} \, \psi}(p_t; a) = \Phi\left(\frac{-a - \mu_{\text{left}}(p_t)}{\sigma_{\text{eff}}(p_t) \sqrt{\psi}}\right) + \exp\left(-\frac{2\mu_{\text{left}}(a)}{\sigma_{\text{eff}}^2}\right) \Phi\left(\frac{-a + \mu_{\text{left}}(p_t)}{\sigma_{\text{eff}}(p_t) \sqrt{\psi}}\right).
$$

### Creep Loss ($ per YES share).
$$
g_{\text{creep}}(b; \mu_{\text{left}}, \sigma_{\text{eff}}, w) = \sigma_w \phi(d_w) + (m_w - b)[1 - \Phi(d_w)],
$$
where:
- $m_w = -\mu_{\text{left}} w$,
- $\sigma_w = \sigma_{\text{eff}} \sqrt{w}$,
- $d_w = \frac{b - m_w}{\sigma_w}$.

### Effective Moments (folding in non-resolving jumps).
$$
\mu_{\text{left}}(p_t) = \mu_{\text{base}}(p_t) + \kappa_{\text{n}}^{\text{tr}} E[Z_t | 0 < Z_t < A_t] + \kappa_{\text{n}}^{\text{tr}} E[Z_t | -A_t < Z_t < 0],
$$

$$
\sigma_{\text{eff}}^2(p_t) = \sigma_{\text{base}}^2(p_t) + \kappa_{\text{n}}^{\text{tr}} E[Z_t^2 | 0 < Z_t < A_t] + \kappa_{\text{n}}^{\text{tr}} E[Z_t^2 | -A_t < Z_t < 0].
$$
```

### Graph: Illustrative Epoch Fair Fee vs. Current Price

- **X-axis** : Current price, ( p ) (in $/YES share)
- **Y-axis** : Epoch fair fee (in $ per share)

#### Data Points

- **Near the Liquidation Barrier** :
    - Fatal jumps become more likely and contribute to the expected loss, so the fee peaks.
- **Far from the Barrier** :
    - The fee is low. Big jumps are unlikely, so expected loss is low.

#### Notes

- Data as of: November 20, 2025
- Source: Messari
- Example inputs used:
    - ( \mu = 0 )
    - ( \sigma = 4 )
    - ( K = 4 )
    - ( K\_{eff} = 30 )
    - ( w = 0 )
    - ( \rho = 0 )

### Section Summary

- The per-epoch fee has two parts:
    1. Expected loss this epoch
    2. A small charge for tying up capital
- The expected-loss piece is the leverage ( L ) times a weighted mix of two risks:
    - Chance a fatal jump hits in the next epoch ( \psi ) multiplied by its typical jump shortfall
    - Chance a slow "creep" hit occurs multiplied by its latency shortfall
- These chances rise as you get closer to liquidation (smaller distance ( a = p\_t - \ell ) ), with market conditions (drift ( \mu\_{eff} ) , volatility ( \sigma\_{eff} ) ) and jumps ( (\kappa\_l, \eta) ) pushing them up or down.
- The jump shortfall shrinks with a larger buffer ( b = \ell - \ell\_{ZE} ) (and is capped at price 0), while the creep shortfall mainly comes from the engine's reaction window ( w ) and also falls with bigger ( b ) or faster execution.
- The capital charge ( (L - 1)p\_0 (r\_f + \rho) \psi ) compensates the financier for lending the extra shares over the epoch. Since fees are pre-paid at the epoch start, intra-epoch discounting is negligible for small ( \psi ) .

### Can Risk be Mitigated?

- The short answer is partially.
- Given the fee formula:[ F\_v(p\_t) = L \left[ J\_y(p\_t; a) g\_{capped \_ jump}(b) + C\_v(p\_t; a) g\_{creep}(b; K\_{eff}, \sigma\_{eff}, \eta) \right] + (L - 1)p\_0 (r\_f + \rho) \psi ]

The provided text does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
# Enabling Leverage on Prediction Markets

There are several levers that can lower the fair fee:

- **Shrink the reaction window:** 
  - \( w \) → lowers creep overshoot
  - \( g_{\text{creep}} = \sigma_w \phi(d_w) + (m_w - b) [1 - \Phi(d_w)] \)
  - \( m_w = -\mu_{\text{eff}}w, \sigma_w = \sigma_{\text{eff}}\sqrt{w}, d_w = \frac{b - m_w}{\sigma_w} \)
  - As \( w \to 0 \), \( g_{\text{creep}} \downarrow 0 \); only jump losses remain.

- **Increase the engine buffer:** 
  - \( b = \ell - \ell_{ZE} \) → lowers both jump and creep loss sizes
  - \( \hat{g}_{\text{jump}}(b) = e^{-\eta - b} (1 - e^{-\eta - b\ell_{ZE}}) \)
  - \( g_{\text{creep}}(\cdot) \) also falls as \( b \uparrow \).

- **Manage leverage:** 
  - Since \( L \ell_{ZE} = (L - 1)p_0 \), smaller \( L \) linearly reduces the total capital at risk.

- **Detect adverse drift/vol:** 
  - \( \to \) re-quote or add buffer if \( \mu_{\text{eff}} \) turns down or \( \sigma_{\psi} \) and \( C_{\psi} \) rise; raise quotes, increase \( b \), cap \( L \), or shorten \( \psi \).

However, the irreducible loss from true jump events remains. That’s where platform design can help.

## Prediction Market Platform Design

Prediction market platform design can raise the effective fill prices during jump-caused liquidations. This could be done via a rebate: The platform could use token emissions or a treasury to decrease the loss. However, this is unsustainable long-term.

A more interesting mechanism would be designing an auction that captures the arbitrage that occurs when new external information comes and redistributes that value to the affected parties, market makers, and financiers.

## Auction Design for Jump Rebate

Simply just changing the transaction ordering method creates a game of hot potato with the least prioritized transaction holding the bag (the loss).

- If one changes transaction ordering to prioritize financiers get their liquidations included first in the block, then this negatively impacts market makers who will take on all their losses.
  
- If market makers are prioritized via cancel-priority ordering (i.e. cancels are prioritized at the top of the block, market makers get priority to cancel their stale quotes before arbitrageors or financiers can liquidate positions into them), then financiers will have no liquidity to close their positions into.
```

# Diagram of Potential Prediction Market Auction

| Time   | Block 0                   | Block 1                   | Block 2                   | Block 3                |
|--------|---------------------------|---------------------------|---------------------------|------------------------|
| t + 1  | Auction proceeds to       | Auction proceeds to       | Auction proceeds to       | Auction proceeds to    |
|        | users affected by jump    | users affected by jump    | users affected by jump    | users affected by jump |
| t + 2  | Regular transaction       | Delay transaction for the | Regular transaction       | Regular transaction    |
|        | submitted at t = 1.05     | auction window until next | submitted at t = 2.25     | submitted at t = 3.15  |
|        |                           | block                     |                           |                        |
| t + 3  | Auction for loop of block | Auction for loop of block | Auction for loop of block |                        |
|        |                           |                           |                           |                        |
| t + 4  |                           |                           |                           |                        |

**Data as of:** November 20, 2025 **Source:** Messari

The provided content does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
Let \( M^{YES}_i \) be the total YES shares in position \( i \) (i.e., \( L_i \times \) number of base shares).

Define the jump loss per YES share for position \( i \) as:
\[ s_i = ( \ell X E_{i} - p_{tr} )_+ \]

Therefore, the total dollar loss across all positions is the sum of all position’s losses:
\[ \sum_j M^{YES}_j s_j \]

Define the percent of losses that will be recovered by the auction proceeds:
\[ \gamma = \min \left( 1, \frac{\Omega}{\sum_j M^{YES}_j s_j} \right) \]

Then per each position \( i \), the rebate per share should be the percentage recovered times the dollar losses per YES share:
\[ \lambda_i = \gamma s_i \]

Each position's post-rebate loss per YES share is:
\[ s'_i = ( \ell X E_{i} - (p_{tr} + \lambda_i) )_+ \]
\[ = ( \ell X E_{i} - p_{tr} - \gamma s_i )_+ \]
\[ = (1 - \gamma) s_i \]

Hence, the financier's jump loss size inside the epoch is scaled:
\[ g^{rebated}_{jump} = (1 - \gamma) g^{capped}_{jump} \]

Plugging this into the per-epoch fee gives:
\[ F^{(rebated)}_v(p_i) = L \left[ J_v(p_i; a) (1 - \gamma) g^{capped}_{jump}(b) + C_v(p_i; a) g_{creep}(b; \mu_{eff}, \sigma_{eff}, w) \right] + (L - 1)p_0 (r_y + \rho) \psi \]

Overall, implementing an auction with rebates to market makers and financiers can be a great way to boost liquidity and lower leverage financing fees to traders. An auction also serves as a good middle ground between market makers and financiers.
```

The provided content does not contain any tables or graphs. Here’s the raw information extracted in markdown format:

```
## Closing Thoughts

Leverage in prediction markets is tricky but far from doomed. In the instant-resolution case (no time to liquidate), a fair fee cancels the upside, so leverage nets out to 1x. But once there’s any chance to liquidate before resolution, leverage can become possible. However, it’s very difficult to forecast all parameters across the entire price path. To make it easier, we can introduce epochs, where a financier only has to price the risk of losses in that small period. Done well, gaps can be turned into predictable, priceable costs.

Further research could explore practical implementations of the above theoretical formulas by empirically calibrating inputs on resolved markets and tailoring the jump size distribution to different market types.
```

## Variables &amp; Notation

### Functions, Operators, Distributions

| Symbol       | Meaning                                          | Units / Range   |
|--------------|--------------------------------------------------|-----------------|
| (W_t)        | Standard Brownian motion                         | —               |
| (E[ \cdot ]) | Expectation operator                             | —               |
| ([x]_+)      | Positive part operator                           | —               |
| (\phi)       | Standard normal probability density function     | —               |
| (\Phi)       | Standard normal cumulative distribution function | —               |

### Prices, Time, &amp; Other General Variables

| Symbol   | Meaning                              | Units / Range                   |
|----------|--------------------------------------|---------------------------------|
| (t)      | Current time                         | time                            |
| (p_0)    | Entry price                          | $/YES share,(0 \leq p_0 \leq 1) |
| (p_t)    | YES price at time(t)                 | $/YES share;(0 \leq p_t \leq 1) |
| (L)      | Leverage (YES shares per base share) | (\geq 1)                        |
| (F)      | Fair upfront fee (per base share)    | $/base share                    |

### Barriers, Buffers, Slippage, &amp; Other Variables

| Symbol   | Meaning   | Units / Range   |
|----------|-----------|-----------------|
|          |           |                 |

| Symbol   | Meaning                                                                           | Units / Range                 |
|----------|-----------------------------------------------------------------------------------|-------------------------------|
| ℓZE      | Zero-equity trigger (selling L shares exactly repays principal)                   | $/YES share; LℓZE = (L - 1)p0 |
| b        | Buffer above ℓZE                                                                  | $/YES share; b ≥ 0            |
| ℓ        | Operational liquidation barrier                                                   | $/YES share; ℓ = ℓZE + b      |
| τℓ       | First time price hits the liquidation barrier ℓ                                   | time                          |
| τ1       | First time price hits 1 (YES resolves)                                            | time                          |
| pτℓ      | Volume-weighted average execution price when price hits the liquidation barrier ℓ | $/YES share, 0 ≤ pτℓ ≤ 1      |
| s        | Shortfall at liquidation vs. ℓZE                                                  | $/YES share; s = (ℓZE - pτℓ)+ |
| g        | Expected shortfall conditional on liquidating before YES                          | $/YES share; g = E[s          |

| Symbol    | Meaning                                                     | Units / Range               |
|-----------|-------------------------------------------------------------|-----------------------------|
| ψ         | Epoch length                                                | time                        |
| Fψ        | Per-epoch fee (per base share)                              | $/base share                |
| Lmax      | Max leverage a financier funds                              | —                           |
| bmin      | Minimum buffer a financier requires                         | $/YES share                 |
| a         | Distance to liquidation at match/roll                       | $/YES share; a = pℓ - ℓ > 0 |
| Jψ(pτ; a) | Exclusive jump-caused liquidation probability in [t, t + ψ) | unitless                    |

| Symbol                      | Meaning                                                      | Units / Range   |
|-----------------------------|--------------------------------------------------------------|-----------------|
| Cψ(pt; a)                   | Exclusive creep-caused liquidation probability in [t, t + ψ) | unitless        |
| g_capped_jump(b)            | Jump shortfall capped at price floor                         | $/YES share     |
| g_creep(b; μ_eff, σ_eff, w) | Creep shortfall (per YES share)                              | $/YES share     |
| r_f                         | Risk-free rate (continuous compounding)                      | 1/time          |
| ρ                           | Financier risk premium (continuous compounding)              | 1/time          |

### Jump Component Variables

| Symbol   | Meaning                                            | Units / Range            |
|----------|----------------------------------------------------|--------------------------|
| κ↑       | Up-jump arrival rate (Poisson)                     | 1/time                   |
| κ↓       | Down-jump arrival rate (Poisson)                   | 1/time                   |
| Z↑       | Up-jump size (price space)                         | $/YES share; Z↑ > 0      |
| Z↓       | Down-jump size (price space)                       | $/YES share; Z↓ < 0      |
| η+       | Up-jump exponential tail parameter (price space)   | 1 per $/YES share        |
| η−       | Down-jump exponential tail parameter (price space) | 1 per $/YES share        |
| A↑       | Up-interior truncation width                       | $/YES share; A↑ = 1 − pt |
| A↓       | Down-interior truncation width                     | $/YES share; A↓ = pt − ℓ |

| Symbol   | Meaning                                                     | Units / Range                   |
|----------|-------------------------------------------------------------|---------------------------------|
| R        | Down-jump magnitude (price space)                           | $/YES share; R > 0, R ∼ Exp(η−) |
| κfatal   | Fatal down-jump hazard                                      | 1/time; κle−η−α                 |
| κYES     | YES resolution up-jump hazard                               | 1/time; κte−η+At                |
| κnr      | Up-interior jump rate (truncated to stay inside)            | 1/time; κt(1 − e−η+At)          |
| κnr      | Down-interior jump rate (truncated to stay inside)          | 1/time; κi(1 − e−η−Ai)          |
| Jmarg    | Marginal fatal-jump liquidation probability in [t, t + ψ]   | unitless                        |
| Hrace    | Probability of Some jump first by ψ                         | unitless                        |
| Jrace    | Exclusive jump-caused liquidation probability in [t, t + ψ] | unitless                        |

| Symbol   | Meaning                                                                                                         | Units / Range        |
|----------|-----------------------------------------------------------------------------------------------------------------|----------------------|
| w        | Reaction/monitor latency after trigger                                                                          | time (e.g., seconds) |
| μeff(pt) | Effective drift incl. interior (non-resolving) jumps                                                            | $/time               |
| σeff(pt) | Effective volatility (diffusion + interior jumps)                                                               | $/√time              |
| Cmarg    | Marginal creep-caused liquidation probability in [t, t + ψ]                                                     | unitless             |
| μ'       | The tilted drift of the distance-to-liquidation process that absorbs the jump clock into a pure-diffusion model | $/time               |

| Symbol          | Meaning                                           | Units/Range      |
|-----------------|---------------------------------------------------|------------------|
| C^race_ψ(pi; a) | Exclusive creep-caused liquidation probability in | unitless         |
|                 | [t, t + ψ]                                        |                  |
| mw              | Latency mean for creep overshoot                  | $/YES share;     |
|                 | mw = −μ_eff w                                     |                  |
| σw              | Latency standard deviation for creep overshoot    | $/YES share;     |
|                 | σw = σ_eff√w                                      |                  |
| dw              | Standardized threshold for creep overshoot        | unitless;        |
|                 | dw = (b − mw)/σw                                  |                  |
| μ_base(pt)      | Chosen baseline drift (per model)                 | $/time           |
| σ_base(pt)      | Chosen baseline volatility (per model)            | $/√time          |
| α               | Selection-drift coefficient in μ_base             | α = α pt(1 − pt) |
|                 | 1/time                                            |                  |
| β               | Constant time-decay level (special case)          | 1/time           |
| β(t)            | Time-decay drift profile;                         | 1/time           |
|                 | μ_base = −β(t)(1 − pt)                            |                  |
| T               | Market deadline / event cutoff                    | time             |
| H               | Time-left to deadline                             | time; H = T − t  |
| θ               | Mean-reversion coefficient in μ_base              | θ = −θ(pt − p̄)  |
|                 | 1/time                                            |                  |

### Auction Variables

| Symbol   | Meaning                          | Units/Range   |
|----------|----------------------------------|---------------|
| Ω        | Auction pot routed to financiers | $             |

| Symbol   | Description                                                | Units                     |
|----------|------------------------------------------------------------|---------------------------|
| si       | Jump loss per YES share for position i                     | $/YES share; si =         |
|          | $(\ell_{E,i} - p_t)+$                                      |                           |
| MYES i   | YES shares in position i                                   | shares;                   |
|          | $MYES_i = L_i \times$ (base shares)                        |                           |
| γ        | Fraction of epoch jump loss covered by auction             | unitless;                 |
|          | $γ = \min\left(1, \frac{\Omega}{\sum_j MYES_j s_j}\right)$ |                           |
| s'i      | Post-rebate jump loss per YES share for position i         | $/YES share; s'i =        |
|          | $(1 - γ) s_i$                                              |                           |
| λi       | Rebate per YES share to position i                         | $/YES share; λ_i = γ s_i$ |

## Fair fee over the entire life of the position

Define $V(p, t)$ as the expected financier loss per base share from state $(p, t)$, with three creep boundaries:

- Continuous hit of $p = 1$ (YES resolution by creep),
- Continuous hit of $p = \ell$ (liquidation by creep),
- The deadline $T$ (unresolved ⇒ NO).

Jumps are not treated as spatial boundaries; instead, jump-to-YES and fatal down-jumps are modeled as Poisson "kill" hazards inside the equation for $V$.

## Setup the boundary/terminal conditions

The state: $\ell &lt; p &lt; 1, t &lt; T$.

## Stopping times:

- Creep YES Resolution: $\tau\_1 = \inf { u \geq t : p\_u = 1 } $
- Creep liquidation: $\tau\_\ell = \inf { u \geq t : p\_u \leq \ell } $
- Deadline: $\tau\_T \equiv T$ (unresolved ⇒ NO)

## Loss at each boundary/terminal:

- Creep YES Resolution (no Loss): $V(1, t) = 0$ for all $t \leq T$.

The provided content does not contain any tables or graphs. Below is the extracted information in markdown format:

### Creep Liquidation

- **Trigger** : at ℓ, fill after latency w with overshoot:[ V(ℓ, t) = L \cdot g\_{creep}(b; \mu\_{left}(p, t), \sigma\_{eff}(p, t), w) ]
Where:[ g\_{creep}(b; \cdot) = w \cdot \phi(d\_w) + (m\_u - b) [1 - \Phi(d\_w)] ]
with:
    - ( m\_w = -\mu\_{left}w )
    - ( \sigma\_w = \sigma\_{eff} \sqrt{w}, )
    - ( d\_w = (b - m\_w)/\sigma\_w. )
- **Deadline (NO)** : instant drop to 0 recovers none of the financed principal:[ V(p, T) = (L - 1) p \quad \text{for } ℓ &lt; p &lt; 1. ]

### Dynamics with Interior and Boundary-Crossing Jumps

We model YES price ( p\_t \in (0, 1) ) over calendar time ( t ) with diffusion and price/time-dependent jumps:

[ dp\_t = \mu\_{base}(p\_t, t) dt + \sigma\_{base}(p\_t, t) dW\_t + dJ\_t, \quad ℓ &lt; p\_t &lt; 1. ]

Where:

- ( \mu\_{base}(p\_t, t) ) is drift ($/time).
- ( \sigma\_{base}(p\_t, t) ) is the diffusion volatility ($/\sqrt{time}).
- ( J\_t ) is a pure jump component with price and time-dependent up/down jump arrival rates and sizes.

### Jump Channels

#### Upward Jump:

- Upward jumps arrive with price and time-dependent intensity ( \kappa\_{+}(p, t) ) (units: 1/time); i.e., the expected frequency per unit of time of upward jumps.
- ( Z\_{T} &gt; 0 ) is a random upward jump size (units: $/YES share) with the PDF of (

#### Downward Jump:

- Downward jumps arrive with price and time-dependent intensity ( \kappa\_{-}(p, t) ) (units: 1/time); i.e., the expected frequency per unit of time of downward jumps.
- ( Z\_{L} &lt; 0 ) is a random downward jump size (units: $/YES share) with the PDF of (

The provided text does not contain any tables or graphs. Instead, it consists of raw information related to price paths and jump processes in prediction markets. Here’s the extracted information in markdown format:

```
We can split the price path into:

- **No jump**: take a diffusion step;
  - \( \mu_{\text{base}}(p_t, t) dt + \sigma_{\text{base}}(p_t, t) dW_t \)

- **Non-resolving jumps**: jumps remain inside \( (\ell, 1) \) with no immediate resolution;
  - Upward Interior: \( z \in (0, 1 - p) \), \( p \mapsto p + z \)
  - Downward Interior: \( z \in (\ell - p, 0) \), \( p \mapsto p + z \)

Jumps outside these windows are treated as boundary-crossing and are accounted for in \( \kappa_{\text{YES}} \) and \( \kappa_{\text{fatal}} \) below.

- **YES-resolving upward jumps**: instant hit of 1;
  - \( Z_\tau \geq 1 - p \)
  - \( \kappa_{\text{YES}}(p, t) = \kappa_{\text{YES}}(p, t) P(Z_\tau \geq 1 - p | p, t) = \kappa_{\text{YES}}(p, t) \int_{1 - p}^\infty f_\tau(z | p, t) dz \)

When this Poisson "kill" event time arrives, future loss drops to 0 instantly. So the continuation value \( V(p, t) \) is removed at rate \( \kappa_{\text{YES}}(p, t) \). In the final equation this shows up as:
  
  \( + \kappa_{\text{YES}}(p, t) \left( 0 - V(p, t) \right) = -\kappa_{\text{YES}}(p, t)V(p, t) \)

- **Fatal down jumps**: instant liquidation;
  - \( Z_\tau \leq \ell - p \)
  - \( \kappa_{\text{fatal}}(p, t) = \kappa_{\text{fatal}}(p, t) P(Z_\tau \leq \ell - p | p, t) = \kappa_{\text{fatal}}(p, t) \int_{-\infty}^{\ell - p} f_\tau(z | p, t) dz \)

When this Poisson "kill" event time arrives, you realize the jump loss \( L g_{\text{capped jump}}(b) \) and then stop. So the continuation value \( V(p, t) \) is added at rate \( \kappa_{\text{fatal}}(p, t) \). In the final equation this shows up as:
  
  \( + \kappa_{\text{fatal}}(p, t) \left( L g_{\text{capped jump}}(b) - V(p, t) \right) \)

The non-resolving jump integrals in the PIDE use only \( z \in (0, 1 - p) \) for down jumps; the boundary-crossing parts are handled by the two hazard terms above, so there is no double counting.
```

The provided content does not contain any tables or graphs. Here’s the extracted information in markdown format:

```
If we reach the market deadline time \( T \) without having hit 1 or \( \ell \), the event is treated as NO; losses beyond \( T \) are as in the terminal condition.

On \( \ell < p < 1 \) and \( t < T \), the time-inhomogeneous Partial Integro-Differential Equation (PIDE) for the life of the position expected loss is:

\[
\frac{\partial V(p, t)}{\partial t} + \mu_{base}(p, t) \frac{\partial V}{\partial p} + \frac{1}{2} \sigma^2_{base}(p, t) \frac{\partial^2 V}{\partial p^2} 
\]

\[
+ \kappa_r(p, t) \int_{1-p}^{0} [V(p + z, t) - V(p, t)] f_1(z | p, t) dz 
\]

\[
+ \kappa_l(p, t) \int_{0}^{p} [V(p + z, t) - V(p, t)] f_1(z | p, t) dz 
\]

\[
- \kappa_{YES}(p, t) V(p, t) \text{ up jump to YES: absorb with 0 loss} 
\]

\[
+ \kappa_{fatal}(p, t) (L g_{capped}^{jump}(b) - V(p, t)) = 0.
\]

Together with the boundary/terminal conditions above,

\[
V(1, t) = 0, \quad V(\ell, t) = L g_{creep}(\cdot), \quad V(p, T) = (L - 1)p_0,
\]

This PIDE yields the full life of the position expected loss.

Parameters may be price and time-dependent: \( \mu_{base}(p, t), \sigma_{base}(p, t), \kappa_r(p, t), \kappa_l(p, t) \). In practice, either calibrate them as functions of \( (p, t) \) or treat them piecewise-constant over short windows (recalibrated as conditions change).

### Present Value Discounting and Capital Charge

To include discounting for \( V \) and the capital charge a financier wants for tying up their capital, modify the PIDE and add the terms 

\[
- r_f(t) V 
\]

for discounting the loss and the capital charge 

\[
(L - 1)p_0 (r_f(t) + \rho(t)).
\]
```

The provided image does not contain any tables or graphs. Here is the extracted raw information in markdown format:

```
### Equation

\[
\frac{\partial V}{\partial t} + \mu_{base}(p, t) \frac{\partial V}{\partial p} + \frac{1}{2} \sigma_{base}(p, t) \frac{\partial^2 V}{\partial p^2} + \kappa_r(p, t) \int_{1-p}^{0} [V(p + z, t) - V(p, t)] f_1(z | p, t) dz + \kappa_l(p, t) \int_{0}^{-p} [V(p + z, t) - V(p, t)] f_1(z | p, t) dz 
\]

\[
- \kappa_{YES}(p, t) V(p, t) + \kappa_{fatal}(p, t) (L g_{capped}^{jump}(b) - V(p, t)) - r_f(t) V(p, t) + (L - 1) p_0 (r_f(t) + \rho(t)) = 0
\]

### Boundaries/Terminal Conditions

\[
V(1, t) = 0, \quad V(\ell, t) = L g_{screep}(b; \mu_{eff}(p, t), \sigma_{eff}(p, t), w), \quad V(p, T) = (L - 1) p_0
\]

### Solving the PDE

A full solution is beyond the scope of this report and could be an interesting area for further exploration. That being said, a clean, closed-form equation, like the epoch-based fair fee, is unlikely. In practice, the best way to solve this problem is through a Monte Carlo simulation.

### Simulation Process

The gist is to run lots of simulated price paths under your chosen jump-diffusion distribution model. On each path, advance to the first of: 
1. A boundary hit (liquidation at ℓ or YES at 1)
2. The next jump arrival
3. The deadline \( T \)

If a boundary hits, record the corresponding loss; if a jump arrives, apply it (jump resolve to YES → zero loss, fatal down jump → jump loss, interior move → continue) and keep simulating from the new price and time state. Accrue capital charge and discount cash flows along the path. The average discounted loss across paths is the full life of the position fair expected loss (the fair fee).
```