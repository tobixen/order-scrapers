# order-scrapers

Append-only **order/purchase history builders** for various shops.  Orders are downloaded from the web and stored locally in jsonl-files.

* No credentials stored.
  * For most shops, user should log into the web shop through the browser, the import script will then catch the browser session cookie and use it.
  * Aliexpress was non-trivial.  It's necessary to run a browser-side script to capture the data from the API-calls, and then run the python script to convert this data to jsonl.
  * Lidl depends on my fork of the [shopping-analyzer](https://github.com/tobixen/shopping-analyzer) (I didn't want to copy the code into this project - though I particularly opted for the AGPL license, making this an option)

## Shops supported as of 2026-06

* svb24.com
* decathlon
* aliexpress.com
* lidl

More to come.  Pull requests adding more shops are welcome.

## Installation

```
make install
```

This auto-detects `uv`, `pipx`, or `pip --user` and installs the four commands
into `~/.local/bin`. (For development: `make dev` for an editable install with
test deps.)

## Usage

Each command appends to a JSONL file, `<shop>-history.jsonl` in the data
directory (see [Configuration](#configuration)), and
de-duplicates on the shop's order id. Run any command with `--help` for the full
option list; the common ones are `-o/--output`, `--update-all` (re-fetch and
rewrite changed records) and `-n/--dry-run`.

```
svb24-history --browser firefox
decathlon-history --update-all
aliexpress-history ~/Downloads/aliexpress-order-api-capture.json
lidl-history --input ~/shopping-analyzer/lidl_receipts.json
lidl-history --fetch --country bg      # run shopping-analyzer first, then ingest
```

### SVB24

**Prices include VAT.** `unit_price` and `amount`, on the line items and in
`invoice.positions`, are gross, as is `invoice.total`; the positions (shipping is
one of them) sum to it. `invoice.subtotal` is the **net** amount, despite its
name, and `invoice.vat` maps each VAT rate to its amount. Never add VAT on top.

The net of a whole order is `invoice.subtotal`. For a single line, when only one
rate in `invoice.vat` has a non-zero amount, it is
`amount * invoice.subtotal / invoice.total`. Don't assume a rate: it differs
between orders.

### Lidl

Without `--fetch`, `lidl-history` ingests whatever `lidl_receipts.json` already
holds. With it, [shopping-analyzer](https://github.com/tobixen/shopping-analyzer)
is run first (spawned as a program — no code is imported from it) to refresh that
file: log in to Lidl+ in the browser beforehand, since that is where the session
cookies come from. `--analyzer` points at the checkout, `--python` at the
interpreter its dependencies are installed for, and `--country` is required —
shopping-analyzer defaults to Germany, and the wrong country's API answers "no
receipts", which is indistinguishable from a good fetch with nothing new.

The downloader runs in a scratch directory on a copy of your receipts file (its
output path is relative to the working directory), so a crashed run cannot
overwrite what you have. New receipts are appended and stamped; a receipt that
came back different from the stored one is reported rather than rewritten, since
it may carry hand corrections — `--update-all` takes the fetched copy, on both
the raw file and the JSONL store.

### AliExpress capture

AliExpress can't be fetched headless (signed `mtop` gateway + anti-bot). Install
the userscript in [`userscripts/`](userscripts/), load your order page, scroll
to load all orders, click the download button, then run `aliexpress-history` on
the downloaded JSON. See [`userscripts/README.md`](userscripts/README.md).

## Configuration

Optional TOML at `~/.config/order-scrapers/config.toml` (or
`$ORDER_SCRAPERS_CONFIG`) sets the data directory and per-shop defaults (output
path, browser, country, input/capture file); command-line flags always win.

The data directory is `$XDG_DATA_HOME/order-scrapers/`
(`~/.local/share/order-scrapers/` when `XDG_DATA_HOME` is unset); the top-level
`data_dir` key moves it, and a shop's `output` overrides it for that shop alone.
Example:

```toml
data_dir = "~/order-history"

[aliexpress]
output = "~/somewhere/else/aliexpress-history.jsonl"

[decathlon]
browser = "firefox"
country = "bg"

[lidl]
input = "~/shopping-analyzer/lidl_receipts.json"  # raw receipts; not under data_dir
analyzer = "~/shopping-analyzer"
country = "bg"
browser = "chromium"
```

## License

AGPL-3.0-or-later. The Lidl support only ingests output from the separate AGPL
[shopping-analyzer](https://github.com/tobixen/shopping-analyzer) project; no
code is copied from it.
