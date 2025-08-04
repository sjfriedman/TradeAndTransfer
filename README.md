# TradeAndTransfer

Automated Wells Fargo to Alpaca transfer system with portfolio rebalancing capabilities.

## Features

### 🏦 Auto Transfer (`auto_transfer.py`)
- **Automated surplus detection**: Calculates surplus funds above your specified threshold
- **Pushcut integration**: Sends mobile notifications for transfer approval
- **2FA automation**: Handles Alpaca 2FA authentication automatically
- **Live trading support**: Switches from paper to live trading account
- **Robust error handling**: Detects and reports actual transfer success/failure

### 📊 Portfolio Rebalancer (`alpaca_trade.py`)
- **Equal weight rebalancing**: Automatically balances your portfolio across specified tickers
- **Buy-only strategy**: Never sells existing positions, only buys to rebalance
- **Cash threshold protection**: Only trades when you have sufficient cash
- **Whole share trading**: Respects broker limitations on fractional shares
- **Preview before execution**: Shows exactly what trades will be made

### 🔧 Wells Fargo Integration (`wells_information.py`)
- **Plaid API integration**: Securely connects to Wells Fargo via Plaid
- **Real-time balance checking**: Gets current account balances
- **Transfer amount calculation**: Determines available funds for transfer

### 🤖 Alpaca Automation (`alpaca_transfer.py`)
- **Playwright browser automation**: Handles complex web interactions
- **Screenshot documentation**: Takes screenshots of each step for debugging
- **Account switching**: Automatically switches between paper and live accounts
- **Transfer completion**: Completes full ACH transfer process

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
playwright install
```

### 2. Environment Configuration
Create a `.env` file with the following variables:

```bash
# Wells Fargo / Plaid Integration
PLAID_APP_KEY=your_plaid_client_id
PLAID_SECRET_KEY=your_plaid_secret_key
WELLS_PLAID_ACCESS_TOKEN=your_wells_fargo_access_token

# Alpaca Trading Account
ALPACA_USERNAME=your_alpaca_email
ALPACA_PASSWORD=your_alpaca_password
AUTH_CODE=your_2fa_secret_code
ALPACA_KEY=your_alpaca_api_key
ALPACA_SECRET=your_alpaca_secret_key

# Transfer Settings
SURPLUS_LEVEL=1000.00
HEADLESS=true
TIMEOUT=30000

# Pushcut Notifications
PUSHCUT_SECRET_KEY=your_pushcut_secret_key
JSONBIN_API_KEY=your_jsonbin_api_key

# Portfolio Rebalancing
TICKER_LIST=AAPL,GOOGL,MSFT,TSLA,NVDA
MIN_CASH_THRESHOLD=100.00
```

### 3. API Setup

#### Plaid (Wells Fargo Access)
1. Create account at [Plaid Dashboard](https://dashboard.plaid.com)
2. Get your Client ID and Secret Key
3. Use Plaid Link to connect your Wells Fargo account
4. Save the access token

#### Alpaca Trading
1. Create account at [Alpaca Markets](https://alpaca.markets)
2. Generate API keys in your dashboard
3. Enable 2FA and save the secret code

#### Pushcut (Mobile Notifications)
1. Install Pushcut app on iOS
2. Create a "TRANSFER" notification
3. Get your secret key from the app

#### JSONBin.io (Response Tracking)
1. Create account at [JSONBin.io](https://jsonbin.io)
2. Get your API key for response tracking

## Usage

### Automatic Transfer
```bash
python auto_transfer.py
```

**Process:**
1. Checks Wells Fargo balance via Plaid
2. Calculates surplus above your threshold
3. Sends Pushcut notification for approval
4. Waits for your YES/NO response
5. Automates Alpaca login and transfer process
6. Reports success/failure with detailed error detection

### Portfolio Rebalancing
```bash
python alpaca_trade.py
```

**Process:**
1. Checks if you have sufficient cash (>$100 default)
2. Gets current positions for your ticker list
3. Calculates equal weight targets
4. Shows proposed buy orders
5. Executes trades after your confirmation

## Security Features

- ✅ **Environment variables**: All API keys stored in `.env` file
- ✅ **Gitignore protection**: Sensitive files excluded from repository
- ✅ **No hardcoded secrets**: All credentials externalized
- ✅ **Screenshot isolation**: Trading screenshots stored locally only
- ✅ **Error handling**: Graceful failure without exposing credentials

## File Structure

```
TradeAndTransfer/
├── auto_transfer.py          # Main transfer automation
├── alpaca_trade.py          # Portfolio rebalancing
├── alpaca_transfer.py       # Alpaca web automation
├── wells_information.py     # Wells Fargo/Plaid integration
├── requirements.txt         # Python dependencies
├── .env                     # Environment variables (not in repo)
├── .gitignore              # Git exclusions
└── README.md               # This file
```

## Important Notes

⚠️ **Paper vs Live Trading**: Default configuration uses Alpaca paper trading. Change `base_url` in the code to enable live trading.

⚠️ **ACH Limits**: Alpaca allows only 1 ACH transfer per trading day in each direction.

⚠️ **API Rate Limits**: Be mindful of API rate limits when running frequently.

⚠️ **Security**: Never commit your `.env` file or any files containing API keys.

## Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is for personal use. Please ensure compliance with your broker's terms of service and applicable financial regulations.

## Disclaimer

This software is for educational and personal use only. Use at your own risk. The authors are not responsible for any financial losses or account issues that may result from using this automation.