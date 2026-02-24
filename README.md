# Amazon Scraper V3

> Production-grade Amazon scraper with proxy pool, browser automation, and concurrent scheduling

## Features

- **Proxy Pool Management** - Smart rotation with health checking
- **Browser Factory** - Playwright-based with anti-detection measures
- **Reusable Actions** - Composable action system for complex workflows
- **Concurrent Scheduler** - Batch queue with priority support
- **Data Extraction** - DOM-based and AI-assisted extraction
- **Real-time Monitoring** - Built-in dashboard with metrics
- **Flexible Storage** - SQLite with export to JSON/CSV/Excel

## Installation

```bash
# Install core dependencies
pip install -e .

# Install with all extras
pip install -e ".[all]"

# Install Playwright browsers
playwright install chromium
```

## Quick Start

```bash
# Scrape single product
amazon-scraper scrape -a B09XGFWK2Z

# Scrape multiple products
amazon-scraper scrape -a B09XGFWK2Z -a B08ZHTG6KG

# Scrape from file
amazon-scraper scrape -f asins.txt -o output.json

# Search Amazon
amazon-scraper search -q "wireless earbuds" --max 20

# Start monitoring dashboard
amazon-scraper monitor
```

## Configuration

Edit `config/default.yaml` to customize settings:

```yaml
amazon:
  default_domain: "us"  # us, cn, jp, uk, de

proxy:
  sources:
    - type: "file"
      path: "config/proxies.json"

browser:
  launch:
    headless: true

scheduler:
  max_concurrent: 5
```

## Project Structure

```
amazon-scraper-v3/
├── config/           # Configuration files
├── src/
│   ├── proxy/        # Proxy pool management
│   ├── browser/      # Browser factory
│   ├── actions/      # Reusable actions
│   ├── scheduler/    # Concurrent scheduler
│   ├── extractor/    # Data extraction
│   ├── monitor/      # Monitoring dashboard
│   ├── storage/      # Data persistence
│   └── cli/          # Command-line interface
├── tests/            # Test suite
├── logs/             # Log files
└── data/             # Data storage
```

## License

MIT
