# Monthly sales report: from six messy exports to one page

**One command cleans the cashier exports, checks them against finance and writes an Excel workbook and a one-page PDF. If the data fails a check, it writes no report and says why.**

The November report shows sales down 9.8%. It traces the largest drops to one product at two branches, starting around day 8.

![One-page report for November 2026: sales fell 9.8% to Rp154.3 million, 88.2% of target, with monthly sales, daily units of Kopi Susu Aren, branch results and the largest changes](images/report.png)

[Open the PDF](output/sales-report-2026-11.pdf) · [Download the Excel file](output/sales-report-2026-11.xlsx)

| | |
| --- | --- |
| **Role** | Practice project |
| **Tools** | Python, SQL (SQLite), Excel |
| **Data** | Simulated. "Rasa Pagi" is a fictional coffee chain with 6 branches and about 35,000 sales lines |
| **Question** | How can a monthly report be repeated without repeating the manual cleaning? |

## What it handles

The cashier system changes in July 2026. June uses semicolons, Indonesian column names, `23.000` and `01/06/2026`. Later months use commas, English names, `23000` and `2026-07-01`.

| Problem in the export | What happens |
| --- | --- |
| Duplicate, void and test lines, and the total row at the bottom | Removed and counted |
| Different spellings, such as `KOPI SUSU AREN` or `Croisant` | Matched with a spelling list |
| Price missing | Filled from the product list |
| Quantity missing or typed as 200 instead of 2 | Rebuilt from the total, price and discount |
| Quantity and total both missing, or a date in the wrong year | Set aside for the branch to correct. The script does not guess |

Every action is counted in the **Data checks** sheet. Lines that need a person are listed in **To correct** with the file and row number.

## When it stops

- More than 1% of the lines need correction.
- Sales differ from the finance recap by more than 1%.
- A month is missing, or the export has new columns.

The 1% limits are an example. They are at the top of [pipeline.py](pipeline.py).

## How it is checked

The [generator](generate_data.py) counts every problem it plants in [truth.json](data/truth.json). The report never reads that file, but the tests do. All planted problems are found in all six months, and the difference from finance equals the lines set aside, to the rupiah.

Checking the finished page also caught a real mistake. The branch list was meant to start with the branch furthest from target, but SQL sorted by a single sale instead of the branch total. The report named Dinoyo (79%) when the answer was Ketintang (75%). There is now a test for that.

## Run it

```sh
python -m pip install -r requirements.txt
python run_report.py 2026-11
python -m unittest discover -s tests      # 16 tests
```

Python 3.10 or newer. To create the data again, run `python generate_data.py`.

| File | Content |
| --- | --- |
| [pipeline.py](pipeline.py) | Reads both formats, cleans, loads SQLite and checks |
| [sql](sql) | One query per question: months, branches, products, drivers and daily sales |
| [findings.py](findings.py) | Turns the numbers into the sentences on page one |
| [excel_report.py](excel_report.py) | Workbook with formulas, so totals can be traced to the sales lines |
| [pdf_report.py](pdf_report.py) | One-page PDF |
| [tests](tests) | Cleaning, totals, findings and the stop rules |

## Limits

- The data is simulated and the November drop was planted. The project shows the process, not a business result.
- The report shows where and when sales changed. It cannot show why, so it asks the reader to check with the branch.
- A new product or spelling must be added to the list first. Until then its lines are set aside.
- The Excel file in `output` was opened and saved once in Excel so that previews show the calculated numbers.

---

Diaz Naufal Argani · [LinkedIn](https://www.linkedin.com/in/diaz-naufal-argani-9aa937455/)
