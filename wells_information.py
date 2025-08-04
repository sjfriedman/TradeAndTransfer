#!/usr/bin/env python3
"""
Wells Fargo Account Information Class

This class retrieves balance information from Wells Fargo via Plaid API.

Required .env variables:
    PLAID_APP_KEY=your_plaid_client_id
    PLAID_SECRET_KEY=your_plaid_secret_key  
    WELLS_PLAID_ACCESS_TOKEN=your_wells_fargo_access_token
"""

import os
import plaid
from plaid import Configuration, ApiClient
from plaid.api import plaid_api
from plaid.model.accounts_get_request import AccountsGetRequest
from dotenv import load_dotenv

class WellsInformation:
    def __init__(self):
        """Initialize Wells Fargo information client"""
        load_dotenv()
        
        self.plaid_client_id = os.getenv("PLAID_APP_KEY")
        self.plaid_secret = os.getenv("PLAID_SECRET_KEY")
        self.wells_access_token = os.getenv("WELLS_PLAID_ACCESS_TOKEN")
        
        # Validate required environment variables
        if not all([self.plaid_client_id, self.plaid_secret, self.wells_access_token]):
            raise ValueError("Missing required environment variables: PLAID_APP_KEY, PLAID_SECRET_KEY, WELLS_PLAID_ACCESS_TOKEN")
        
        # Initialize Plaid client
        self.plaid_client = self._initialize_plaid_client()
    
    def _initialize_plaid_client(self):
        """Initialize and return Plaid API client"""
        try:
            plaid_conf = Configuration(
                host=plaid.Environment.Production,
                api_key={"clientId": self.plaid_client_id, "secret": self.plaid_secret}
            )
            return plaid_api.PlaidApi(ApiClient(plaid_conf))
        except Exception as e:
            raise Exception(f"Failed to initialize Plaid client: {e}")
    
    def get_account_info(self):
        """
        Get Wells Fargo account balance information
        
        Returns:
            dict: {
                'total_balance': float,
                'transferable_balance': float,
                'account_name': str
            }
            or None if account not found or error occurs
        """
        try:
            # Get account information from Plaid
            request = AccountsGetRequest(access_token=self.wells_access_token)
            response = self.plaid_client.accounts_get(request)
            accounts = response['accounts']
            
            # Find Wells Fargo checking account
            for account in accounts:
                account_type = str(account.get('type', ''))
                subtype = str(account.get('subtype', ''))
                
                if account_type == 'depository' and subtype == 'checking':
                    current_balance = float(account['balances']['current'] or 0)
                    available_balance = account['balances'].get('available')
                    available_balance = float(available_balance) if available_balance is not None else current_balance
                    account_name = account.get('name', 'Wells Fargo Checking')
                    
                    return {
                        'total_balance': current_balance,
                        'transferable_balance': available_balance,
                        'account_name': account_name
                    }
            
            print("No Wells Fargo checking account found")
            return None
            
        except Exception as e:
            print(f"Error getting Wells Fargo account info: {e}")
            return None
    
    def get_balance(self):
        """
        Simplified method to get just the balances
        
        Returns:
            dict: {'total_balance': float, 'transferable_balance': float} or None
        """
        account_info = self.get_account_info()
        if account_info:
            return {
                'total_balance': account_info['total_balance'],
                'transferable_balance': account_info['transferable_balance']
            }
        return None

def main():
    """Main function for testing"""
    try:
        wells = WellsInformation()
        info = wells.get_account_info()
        
        if info:
            print("Wells Fargo Account Information")
            print("=" * 40)
            print(f"Account: {info['account_name']}")
            print(f"Total Balance: ${info['total_balance']:,.2f}")
            print(f"Transferable Balance: ${info['transferable_balance']:,.2f}")
        else:
            print("Failed to retrieve account information")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()