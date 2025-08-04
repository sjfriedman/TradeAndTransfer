#!/usr/bin/env python3
"""
Alpaca Portfolio Rebalancing Script

This script:
1. Checks if Alpaca account has over $100 in cash
2. Gets current positions for tickers from TICKER_LIST in .env
3. Calculates equal weight target allocations
4. Buys shares to balance positions (no selling)
5. Gets as close as possible to equal allocation with available cash

Required .env variables:
    ALPACA_KEY=your_alpaca_api_key
    ALPACA_SECRET=your_alpaca_secret_key
    TICKER_LIST=AAPL,GOOGL,MSFT,TSLA (comma-separated)
    MIN_CASH_THRESHOLD=100.00 (optional, defaults to 100)
"""

import os
import math
from dotenv import load_dotenv
import alpaca_trade_api as tradeapi
from datetime import datetime

class AlpacaTrader:
    def __init__(self):
        load_dotenv()
        
        self.alpaca_key = os.getenv('ALPACA_KEY')
        self.alpaca_secret = os.getenv('ALPACA_SECRET')
        self.ticker_list = os.getenv('TICKER_LIST', '').split(',')
        self.min_cash_threshold = float(os.getenv('MIN_CASH_THRESHOLD', '100.00'))
        
        # Clean up ticker list
        self.ticker_list = [ticker.strip().upper() for ticker in self.ticker_list if ticker.strip()]
        
        # Validate required environment variables
        if not self.alpaca_key or not self.alpaca_secret:
            raise ValueError("ALPACA_KEY and ALPACA_SECRET must be set in .env file")
        
        if not self.ticker_list:
            raise ValueError("TICKER_LIST must be set in .env file (e.g., TICKER_LIST=AAPL,GOOGL,MSFT)")
        
        # Initialize Alpaca API client
        try:
            self.alpaca_api = tradeapi.REST(
                self.alpaca_key,
                self.alpaca_secret,
                base_url='https://paper-api.alpaca.markets'  # Change to live when ready
            )
            print("Connected to Alpaca Paper Trading")
        except Exception as e:
            raise Exception(f"Failed to initialize Alpaca API client: {e}")
        
        print(f"Monitoring tickers: {', '.join(self.ticker_list)}")
        print(f"Minimum cash threshold: ${self.min_cash_threshold:.2f}")
    
    def get_account_info(self):
        """Get account balance and buying power"""
        try:
            account = self.alpaca_api.get_account()
            cash = float(account.cash)
            buying_power = float(account.buying_power)
            portfolio_value = float(account.portfolio_value)
            
            print(f"\nAccount Information:")
            print(f"  Cash: ${cash:,.2f}")
            print(f"  Buying Power: ${buying_power:,.2f}")
            print(f"  Portfolio Value: ${portfolio_value:,.2f}")
            
            return {
                'cash': cash,
                'buying_power': buying_power,
                'portfolio_value': portfolio_value
            }
        except Exception as e:
            print(f"Error getting account info: {e}")
            return None
    
    def get_current_positions(self):
        """Get current positions for tracked tickers"""
        try:
            all_positions = self.alpaca_api.list_positions()
            tracked_positions = {}
            
            print(f"\nCurrent Positions:")
            
            for ticker in self.ticker_list:
                tracked_positions[ticker] = {
                    'qty': 0.0,
                    'market_value': 0.0,
                    'current_price': 0.0
                }
            
            # Get positions we currently hold
            for position in all_positions:
                symbol = position.symbol.upper()
                if symbol in self.ticker_list:
                    tracked_positions[symbol] = {
                        'qty': float(position.qty),
                        'market_value': float(position.market_value),
                        'current_price': float(position.current_price)
                    }
            
            # Get current prices for tickers we don't hold
            for ticker in self.ticker_list:
                if tracked_positions[ticker]['current_price'] == 0.0:
                    try:
                        latest_trade = self.alpaca_api.get_latest_trade(ticker)
                        tracked_positions[ticker]['current_price'] = float(latest_trade.price)
                    except Exception as e:
                        print(f"  Warning: Could not get price for {ticker}: {e}")
                        continue
                
                pos = tracked_positions[ticker]
                print(f"  {ticker}: {pos['qty']:.4f} shares @ ${pos['current_price']:.2f} = ${pos['market_value']:.2f}")
            
            return tracked_positions
        except Exception as e:
            print(f"Error getting positions: {e}")
            return None
    
    def calculate_target_allocations(self, positions, available_cash):
        """Calculate target allocations for equal weighting"""
        total_portfolio_value = sum(pos['market_value'] for pos in positions.values()) + available_cash
        target_value_per_ticker = total_portfolio_value / len(self.ticker_list)
        
        print(f"\nTarget Allocation Calculation:")
        print(f"  Total Portfolio Value: ${total_portfolio_value:,.2f}")
        print(f"  Target Value per Ticker: ${target_value_per_ticker:,.2f}")
        print(f"  Target Percentage per Ticker: {100/len(self.ticker_list):.2f}%")
        
        buy_orders = []
        total_buy_cost = 0.0
        
        print(f"\nRebalancing Analysis:")
        
        for ticker in self.ticker_list:
            pos = positions[ticker]
            current_value = pos['market_value']
            current_price = pos['current_price']
            
            if current_price <= 0:
                print(f"  {ticker}: Skipping (no price data)")
                continue
            
            deficit = target_value_per_ticker - current_value
            
            if deficit > 0:
                # Need to buy more
                shares_to_buy = deficit / current_price
                shares_to_buy_whole = math.floor(shares_to_buy)  # Only whole shares
                cost = shares_to_buy_whole * current_price
                
                if shares_to_buy_whole > 0 and cost <= available_cash - total_buy_cost:
                    buy_orders.append({
                        'ticker': ticker,
                        'shares': shares_to_buy_whole,
                        'price': current_price,
                        'cost': cost,
                        'deficit': deficit
                    })
                    total_buy_cost += cost
                    print(f"  {ticker}: Buy {shares_to_buy_whole} shares for ${cost:.2f} (deficit: ${deficit:.2f})")
                else:
                    if shares_to_buy_whole == 0:
                        print(f"  {ticker}: Deficit ${deficit:.2f} too small for 1 share @ ${current_price:.2f}")
                    else:
                        print(f"  {ticker}: Not enough cash for {shares_to_buy_whole} shares (${cost:.2f})")
            else:
                print(f"  {ticker}: Already balanced (surplus: ${-deficit:.2f})")
        
        print(f"\nTotal Buy Orders Cost: ${total_buy_cost:.2f}")
        print(f"Remaining Cash After Orders: ${available_cash - total_buy_cost:.2f}")
        
        return buy_orders
    
    def execute_buy_orders(self, buy_orders):
        """Execute the calculated buy orders"""
        if not buy_orders:
            print("\nNo buy orders to execute")
            return True
        
        print(f"\nExecuting {len(buy_orders)} buy orders...")
        
        successful_orders = 0
        failed_orders = 0
        
        for order in buy_orders:
            try:
                print(f"  Placing order: Buy {order['shares']} shares of {order['ticker']} @ ${order['price']:.2f}")
                
                # Place market buy order
                submitted_order = self.alpaca_api.submit_order(
                    symbol=order['ticker'],
                    qty=order['shares'],
                    side='buy',
                    type='market',
                    time_in_force='day'
                )
                
                print(f"    Order submitted successfully: {submitted_order.id}")
                successful_orders += 1
                
            except Exception as e:
                print(f"    Error placing order for {order['ticker']}: {e}")
                failed_orders += 1
        
        print(f"\nOrder Execution Summary:")
        print(f"  Successful: {successful_orders}")
        print(f"  Failed: {failed_orders}")
        
        return failed_orders == 0
    
    def run_rebalancing(self):
        """Main rebalancing logic"""
        print("Alpaca Portfolio Rebalancer Starting...")
        print("=" * 50)
        
        try:
            # Step 1: Get account information
            account_info = self.get_account_info()
            if not account_info:
                return False
            
            # Step 2: Check minimum cash threshold
            available_cash = account_info['cash']
            if available_cash < self.min_cash_threshold:
                print(f"\nInsufficient cash for rebalancing")
                print(f"  Available: ${available_cash:.2f}")
                print(f"  Required: ${self.min_cash_threshold:.2f}")
                print(f"  Need ${self.min_cash_threshold - available_cash:.2f} more")
                return False
            
            print(f"\nSufficient cash available: ${available_cash:.2f}")
            
            # Step 3: Get current positions
            positions = self.get_current_positions()
            if positions is None:
                return False
            
            # Step 4: Calculate target allocations and buy orders
            buy_orders = self.calculate_target_allocations(positions, available_cash)
            
            # Step 5: Execute buy orders
            if buy_orders:
                user_input = input(f"\nProceed with {len(buy_orders)} buy orders? (y/n): ").lower().strip()
                if user_input in ['y', 'yes']:
                    success = self.execute_buy_orders(buy_orders)
                    if success:
                        print("\nRebalancing completed successfully!")
                    else:
                        print("\nRebalancing completed with some errors")
                    return success
                else:
                    print("Rebalancing cancelled by user")
                    return False
            else:
                print("\nPortfolio is already balanced - no trades needed")
                return True
                
        except Exception as e:
            print(f"Error during rebalancing: {e}")
            return False

def main():
    """Main entry point"""
    try:
        trader = AlpacaTrader()
        trader.run_rebalancing()
    except Exception as e:
        print(f"Fatal error: {e}")

if __name__ == "__main__":
    main()