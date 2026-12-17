# finwrangle
Tools to make wrangling investment statement data easier

## Workflow for processing transaction data

TODO


## Workflow for processing new statements (2026-12-05)

1. Download the pdf of the monthly statement
2. Parse the statement into markdown (docling)
3. Manually clean up the markdown so that only the price and balance table data remain
4. Run the update_prices_positions function to update the price and balance history data