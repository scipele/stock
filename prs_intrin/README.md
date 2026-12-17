## Parse Intrinsic Value Data


## Related Files:
| const_name | full_path_location | Purpose
| :--- | :--- | :--- |
| `INPUT_ORDER_FILE` | `/home/dev/stock/prs_intrin/input/ticker_order.csv` | `provides the desired final order of the data by ticker` |
| `RAW_DATA_FILE` | `/home/dev/stock/prs_intrin/input/raw_data.csv` | `copy and pasted data from program` |
| `OUTPUT_FILE` | `/home/dev/stock/prs_intrin/output/stock_intrinsic.csv` | `final cleaned results in order` |

##
1. Program reads the INPUT_ORDER_FILE into a struct setup with the desired order
2. Searches for the matching ticker in the 'raw_data.csv' file
3. Keeps track of whether or not a match was found
4. writes the output to the output file and screen