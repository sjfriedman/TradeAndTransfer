#!/usr/bin/env python3
"""
Automatic Surplus Transfer Script with Pushcut Notifications

This script:
1. Gets Wells Fargo account balance via get_wells_information.py
2. Gets Alpaca account balance via Alpaca API
3. Calculates surplus (transferable_balance - SURPLUS_LEVEL)
4. Sends Pushcut notification asking for transfer confirmation
5. Waits for user response via Pushcut notification actions
6. If approved and surplus > 0, transfers that amount from Wells Fargo to Alpaca
7. If surplus <= 0, no transfer is made

Required .env variables:
    SURPLUS_LEVEL=amount_to_keep_in_wells_fargo (e.g., 1000.00)
    ALPACA_KEY=your_alpaca_api_key
    PUSHCUT_SECRET_KEY=your_pushcut_secret_key
    JSONBIN_API_KEY=your_jsonbin_api_key (optional - for background responses)
    (plus all variables needed for Wells and Alpaca scripts)

Required Pushcut Notifications (must be created in your Pushcut app):
    - TRANSFER (basic notification - YES/NO buttons will send background requests to JSONBin.io)

How it works:
    - Uses JSONBin.io for secure YES/NO response tracking
    - Script creates a temporary JSON bin for each session
    - YES/NO buttons in Pushcut send background HTTP requests to update the bin
    - Script polls the bin to detect your choice
    - Fallback to manual console input if JSONBin.io is not configured

Features:
    - True background operation - no apps will open when you tap YES/NO
    - Secure private JSON storage for responses
    - Works perfectly for remote server deployment
    - Background HTTP requests using Pushcut's urlBackgroundOptions
"""

import os
import asyncio
import requests
import json
import time
import uuid
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime, timedelta
from wells_information import WellsInformation
from alpaca_transfer import AlpacaTransferBot
import alpaca_trade_api as tradeapi

class AutoTransferBot:
    def __init__(self):
        load_dotenv()
        
        self.surplus_level = float(os.getenv('SURPLUS_LEVEL', '0'))
        self.alpaca_key = os.getenv('ALPACA_KEY')
        self.alpaca_secret = os.getenv('ALPACA_SECRET')
        self.pushcut_key = os.getenv('PUSHCUT_SECRET_KEY')
        
        # Initialize Wells Fargo client
        try:
            self.wells_client = WellsInformation()
        except Exception as e:
            print(f"Failed to initialize Wells client: {e}")
            self.wells_client = None
        
        # Initialize Alpaca API client
        self.alpaca_api = None
        if self.alpaca_key and self.alpaca_secret:
            try:
                self.alpaca_api = tradeapi.REST(
                    self.alpaca_key,
                    self.alpaca_secret,
                    base_url='https://paper-api.alpaca.markets'  # Use paper for testing, change to live when ready
                )
            except Exception as e:
                print(f"Failed to initialize Alpaca API client: {e}")
        
        # Initialize JSONBin.io for response tracking
        self.jsonbin_key = os.getenv('JSONBIN_API_KEY')
        self.session_id = str(uuid.uuid4())[:8]
        self.response_bin_id = None  # Will be created when needed
        
        if not self.jsonbin_key:
            print("JSONBin API key not configured - will use fallback method")
    
    
    def get_wells_balance(self):
        """Get Wells Fargo account information"""
        print("Getting Wells Fargo account information...")
        
        if not self.wells_client:
            print("Wells client not initialized")
            return None
        
        wells_info = self.wells_client.get_account_info()
        if not wells_info:
            print("Failed to get Wells Fargo account information")
            return None
            
        print(f"Wells Fargo Account: {wells_info['account_name']}")
        print(f"Total Balance: ${wells_info['total_balance']:,.2f}")
        print(f"Transferable Amount: ${wells_info['transferable_balance']:,.2f}")
        
        return wells_info
    
    def get_alpaca_balance(self):
        """Get Alpaca account balance"""
        print("Getting Alpaca account information...")
        
        try:
            if not self.alpaca_key or not self.alpaca_secret:
                print("Alpaca API credentials not found in .env")
                return {"cash": 0.0, "portfolio_value": 0.0}
            
            account = self.alpaca_api.get_account()
            cash = float(account.cash)
            portfolio_value = float(account.portfolio_value)
            
            print(f"Alpaca Account Found")
            print(f"Cash: ${cash:,.2f}")
            print(f"Portfolio Value: ${portfolio_value:,.2f}")
            
            return {
                "cash": cash,
                "portfolio_value": portfolio_value
            }
            
        except Exception as e:
            print(f"Error getting Alpaca balance: {e}")
            return {"cash": 0.0, "portfolio_value": 0.0}
    
    def calculate_surplus(self, transferable_amount):
        """Calculate surplus amount after keeping SURPLUS_LEVEL"""
        surplus = transferable_amount - self.surplus_level
        
        print(f"\nSurplus Calculation:")
        print(f"   Transferable Amount: ${transferable_amount:,.2f}")
        print(f"   Surplus Level (keep): ${self.surplus_level:,.2f}")
        print(f"   Surplus Available: ${surplus:,.2f}")
        
        return surplus
    
    def create_response_bin(self):
        """Create a JSONBin.io bin to store user response"""
        if not self.jsonbin_key:
            return None
            
        try:
            url = "https://api.jsonbin.io/v3/b"
            headers = {
                'Content-Type': 'application/json',
                'X-Master-Key': self.jsonbin_key,
                'X-Bin-Name': f'transfer-response-{self.session_id}',
                'X-Bin-Private': 'true'
            }
            
            # Initial data structure for the response
            initial_data = {
                "session_id": self.session_id,
                "response": None,
                "timestamp": None,
                "status": "waiting"
            }
            
            response = requests.post(url, json=initial_data, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                bin_id = data['metadata']['id']
                return bin_id
            else:
                print(f"Failed to create JSONBin: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"Error creating JSONBin: {e}")
            return None

    def send_interactive_pushcut_notification(self, wells_info, alpaca_info, surplus):
        """Send interactive Pushcut notification asking for transfer confirmation"""
        print("Sending interactive Pushcut notification...")
        
        if not self.pushcut_key:
            print("PUSHCUT_SECRET_KEY not found in .env")
            print("Cannot proceed without Pushcut notification capability")
            return False
        
        # Create JSONBin for response tracking
        self.response_bin_id = self.create_response_bin()
        if not self.response_bin_id:
            print("Failed to create response bin - falling back to console input")
            return self._manual_confirmation(wells_info, alpaca_info, surplus)
        
        # Create notification message with exact formatting requested
        wells_total = wells_info['total_balance']
        wells_transferable = wells_info['transferable_balance']
        alpaca_total = alpaca_info['cash'] + alpaca_info['portfolio_value']
        
        # Format message exactly as requested
        message = f"""Would you like to transfer money?
Wells Fargo Total Balance: ${wells_total:.2f}
Wells Fargo Transferable Balance: ${wells_transferable:.2f}
Alpaca Balance: ${alpaca_total:.2f}"""
        
        if surplus <= 0:
            # Even if no surplus, still ask but it will be clear no transfer is possible
            message += f"\n\nNo surplus available for transfer (${surplus:.2f})"
        else:
            message += f"\n\nSurplus available: ${surplus:.2f}"
        
        # Send interactive notification with Yes/No actions
        # Use the single "TRANSFER" notification
        success = self._send_pushcut_message("TRANSFER", "Transfer Request", message, with_actions=True)
        
        if success:
            # Wait for user response
            user_choice = self.wait_for_pushcut_response()
            
            # If no surplus but user said yes, treat as no
            if surplus <= 0:
                return False
            
            return user_choice
        else:
            print("Failed to send Pushcut notification")
            print("Cannot proceed without notification capability")
            return False
    
    def _manual_confirmation(self, wells_info, alpaca_info, surplus):
        """Fallback manual confirmation when JSONBin is not available"""
        print("\nUsing manual confirmation")
        print(f"Wells Fargo Balance: ${wells_info['total_balance']:.2f}")
        print(f"Alpaca Balance: ${alpaca_info['cash'] + alpaca_info['portfolio_value']:.2f}")
        
        if surplus <= 0:
            print(f"No surplus available (${surplus:.2f})")
            return False
        
        print(f"Surplus available: ${surplus:.2f}")
        while True:
            choice = input("Do you want to transfer? (y/n): ").lower().strip()
            if choice in ['y', 'yes']:
                return True
            elif choice in ['n', 'no']:
                return False
            else:
                print("Please enter 'y' or 'n'")
    
    def _send_pushcut_message(self, notification_name, title, message, with_actions=False):
        """Helper method to send Pushcut notification"""
        try:
            # Use the correct Pushcut webhook URL format
            url = f"https://api.pushcut.io/{self.pushcut_key}/notifications/{notification_name}"
            
            payload = {
                "title": title,
                "text": message,
                "isTimeSensitive": True
            }
            
            # Add actions for interactive notifications using JSONBin.io
            if with_actions and self.response_bin_id:
                # Create background request actions for JSONBin.io
                payload["actions"] = [
                    {
                        "name": "YES",
                        "url": f"https://api.jsonbin.io/v3/b/{self.response_bin_id}",
                        "urlBackgroundOptions": {
                            "httpMethod": "PUT",
                            "httpContentType": "application/json",
                            "httpHeader": [
                                {"key": "X-Master-Key", "value": self.jsonbin_key}
                            ],
                            "httpBody": json.dumps({
                                "session_id": self.session_id,
                                "response": "yes",
                                "timestamp": datetime.now().isoformat(),
                                "status": "completed"
                            })
                        }
                    },
                    {
                        "name": "NO", 
                        "url": f"https://api.jsonbin.io/v3/b/{self.response_bin_id}",
                        "urlBackgroundOptions": {
                            "httpMethod": "PUT",
                            "httpContentType": "application/json",
                            "httpHeader": [
                                {"key": "X-Master-Key", "value": self.jsonbin_key}
                            ],
                            "httpBody": json.dumps({
                                "session_id": self.session_id,
                                "response": "no",
                                "timestamp": datetime.now().isoformat(),
                                "status": "completed"
                            })
                        }
                    }
                ]

            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                return True
            else:
                print(f"Pushcut API error: {response.status_code} - {response.text}")
                if response.status_code == 404:
                    print(f"Notification '{notification_name}' not found in your Pushcut app")
                    print("Please create this notification in the Pushcut app first")
                return False
                
        except Exception as e:
            print(f"Error sending Pushcut notification: {e}")
            return False
    
    def wait_for_pushcut_response(self):
        """Wait for user response via JSONBin.io"""
        print("Waiting for your response via Pushcut notification...")
        print("Tap YES/NO in the notification to respond.")
        print("Press Ctrl+C to cancel.")
        
        start_time = datetime.now()
        
        while True:
            response = self._check_jsonbin_response(start_time)
            if response is not None:
                result = "YES" if response else "NO"
                print(f"{result} response received")
                return response
            
            time.sleep(2)
    

    
    def _check_jsonbin_response(self, start_time):
        """Check JSONBin.io for response"""
        if not self.response_bin_id or not self.jsonbin_key:
            return None
            
        try:
            url = f"https://api.jsonbin.io/v3/b/{self.response_bin_id}"
            headers = {'X-Master-Key': self.jsonbin_key}
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                record = data.get('record', {})
                
                status = record.get('status')
                user_response = record.get('response')
                
                if status == 'completed' and user_response:
                    return user_response.lower() == 'yes'
            
            return None
            
        except Exception as e:
            print(f"Error checking response: {e}")
            return None
    
    def cleanup_response_bin(self):
        """Clean up the temporary response bin"""
        if not self.response_bin_id or not self.jsonbin_key:
            return
            
        try:
            url = f"https://api.jsonbin.io/v3/b/{self.response_bin_id}"
            headers = {
                'X-Master-Key': self.jsonbin_key
            }
            
            response = requests.delete(url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                print(f"Failed to clean up response bin: {response.status_code}")
                
        except Exception as e:
            print(f"Error cleaning up response bin: {e}")

    
    async def transfer_to_alpaca(self, amount):
        """Transfer specified amount to Alpaca"""
        print(f"\nStarting transfer of ${amount:,.2f} to Alpaca...")
        
        # Create custom AlpacaTransferBot that completes the full transfer
        bot = AlpacaTransferBot()
        bot.transfer_amount = str(amount)  # Set the transfer amount
        
        try:
            await bot.setup_browser()
            await bot.navigate_to_alpaca()
            await bot.login()
            await bot.navigate_to_transfer_page()
            
            # Complete the full transfer with verification pause
            await bot.complete_transfer_flow(amount)
            
            print(f"Successfully completed transfer of ${amount:,.2f} to Alpaca!")
            return True
            
        except Exception as e:
            print(f"Transfer failed: {e}")
            return False
        finally:
            await bot.cleanup()
    
    async def run(self):
        """Main execution function"""
        print("Auto Transfer Bot Starting...")
        print("=" * 50)
        
        try:
            # Step 1: Get Wells Fargo balance
            wells_info = self.get_wells_balance()
            if not wells_info:
                return False
            
            # Step 2: Get Alpaca balance
            alpaca_info = self.get_alpaca_balance()
            
            # Step 3: Calculate surplus
            transferable_amount = wells_info['transferable_balance']
            surplus = self.calculate_surplus(transferable_amount)
            
            # Step 4: Send interactive Pushcut notification and wait for response
            user_wants_transfer = self.send_interactive_pushcut_notification(wells_info, alpaca_info, surplus)
            
            # Step 5: Handle response
            if surplus <= 0:
                print(f"\nNo transfer needed. Surplus is ${surplus:,.2f}")
                print(f"   Keeping ${self.surplus_level:,.2f} in Wells Fargo as requested.")
                return True
            
            if not user_wants_transfer:
                print(f"\nTransfer cancelled by user.")
                print(f"   Surplus of ${surplus:,.2f} available but not transferring.")
                print(f"   Keeping ${wells_info['transferable_balance']:,.2f} in Wells Fargo.")
                return True
            
            print(f"\nUser approved transfer of ${surplus:,.2f}!")
            print("Proceeding with transfer...")
            
            # Step 6: Transfer to Alpaca (only if user approved)
            success = await self.transfer_to_alpaca(surplus)
            
            if success:
                print(f"\nMoney Transfer Complete!")
                print(f"   Amount Transferred: ${surplus:,.2f}")
                print(f"   Remaining in Wells Fargo: ${self.surplus_level:,.2f}")
                
                # Send success notification using the same TRANSFER notification
                success_message = f"Money transfer completed successfully!\n\nTransferred: ${surplus:.2f}\nRemaining in Wells: ${self.surplus_level:.2f}"
                self._send_pushcut_message("TRANSFER", "Transfer Completed", success_message)
            else:
                print(f"\nTransfer failed. Please check logs and try again.")
                
                # Send failure notification using the same TRANSFER notification
                failure_message = f"Transfer failed!\n\nAttempted amount: ${surplus:.2f}\nPlease check the logs and try again."
                self._send_pushcut_message("TRANSFER", "Transfer Failed", failure_message)
            
            return success
            
        finally:
            # Always clean up the response bin
            self.cleanup_response_bin()

async def main():
    """Main entry point"""
    try:
        bot = AutoTransferBot()
        await bot.run()
    except Exception as e:
        print(f"Fatal error: {e}")

if __name__ == "__main__":
    asyncio.run(main())