#!/usr/bin/env python3
"""
Alpaca Transfer Automation Script
Automates login and navigation to ACH deposit setup
"""

import os
import asyncio
from datetime import datetime
from pathlib import Path
import pyotp
from dotenv import load_dotenv
from playwright.async_api import async_playwright

# Load environment variables
load_dotenv()

class AlpacaTransferBot:
    def __init__(self):
        self.username = os.getenv('ALPACA_USERNAME')
        self.password = os.getenv('ALPACA_PASSWORD')
        self.auth_code = os.getenv('AUTH_CODE')
        self.headless = os.getenv('HEADLESS', 'true').lower() == 'true'
        self.timeout = int(os.getenv('TIMEOUT', '30000'))
        
        # Validate required environment variables
        if not self.username or not self.password:
            raise ValueError("ALPACA_USERNAME and ALPACA_PASSWORD must be set in .env file")
        
        # Create screenshots directory
        self.screenshots_dir = Path("screenshots")
        self.screenshots_dir.mkdir(exist_ok=True)
        
        self.browser = None
        self.context = None
        self.page = None
    
    def get_2fa_code(self):
        """Generate 2FA code using pyotp"""
        if not self.auth_code:
            return None
        
        try:
            totp = pyotp.TOTP(self.auth_code)
            code = totp.now()
            print(f"Generated 2FA code: {code}")
            return code
        except Exception as e:
            print(f"Error generating 2FA code: {e}")
            return None
    
    async def take_screenshot(self, name: str, full_page: bool = True):
        """Take a screenshot for debugging"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{name}.png"
        filepath = self.screenshots_dir / filename
        
        try:
            await self.page.screenshot(path=str(filepath), full_page=full_page)
            print(f"Screenshot saved: {filepath}")
        except Exception as e:
            print(f"Error taking screenshot {name}: {e}")
    
    async def wait_for_page_load(self, timeout: int = None):
        """Wait for page to fully load"""
        if timeout is None:
            timeout = self.timeout
        
        try:
            await self.page.wait_for_load_state('networkidle', timeout=timeout)
            await asyncio.sleep(1)
        except Exception as e:
            print(f"Page load timeout: {e}")
    
    async def setup_browser(self):
        """Initialize Playwright browser"""
        print("Setting up browser...")
        self.playwright = await async_playwright().start()
        
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-blink-features=AutomationControlled'
            ]
        )
        
        self.context = await self.browser.new_context(
            viewport={'width': 1280, 'height': 720},
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        self.page = await self.context.new_page()
        self.page.set_default_timeout(self.timeout)
        print("Browser setup complete")
    
    async def navigate_to_alpaca(self):
        """Navigate to Alpaca website"""
        print("Navigating to Alpaca...")
        
        try:
            await self.page.goto('https://app.alpaca.markets/', wait_until='domcontentloaded')
            await self.wait_for_page_load()
            await self.take_screenshot("01_alpaca_homepage")
            print("Successfully navigated to Alpaca")
        except Exception as e:
            print(f"Error navigating to Alpaca: {e}")
            await self.take_screenshot("error_navigation")
            raise
    
    async def login(self):
        """Handle Alpaca login process"""
        print(f"Logging in as {self.username}...")
        
        try:
            # Find and fill username field
            username_selectors = [
                'input[name="username"]', 'input[type="email"]', 'input[placeholder*="email" i]',
                'input[placeholder*="username" i]', '#username', '#email'
            ]
            
            username_field = None
            for selector in username_selectors:
                try:
                    username_field = await self.page.wait_for_selector(selector, timeout=5000)
                    print(f"Found username field with selector: {selector}")
                    break
                except:
                    continue
            
            if not username_field:
                # Try clicking sign-in button first
                signin_selectors = [
                    'a[href*="login"]', 'button:has-text("Sign In")', 'button:has-text("Log In")',
                    'a:has-text("Sign In")', 'a:has-text("Log In")'
                ]
                
                for selector in signin_selectors:
                    try:
                        signin_button = await self.page.wait_for_selector(selector, timeout=5000)
                        await signin_button.click()
                        print(f"Clicked sign-in button: {selector}")
                        await self.wait_for_page_load()
                        await self.take_screenshot("02_after_signin_click")
                        break
                    except:
                        continue
                
                # Try to find username field again
                for selector in username_selectors:
                    try:
                        username_field = await self.page.wait_for_selector(selector, timeout=5000)
                        print(f"Found username field after clicking sign-in: {selector}")
                        break
                    except:
                        continue
            
            if not username_field:
                raise Exception("Could not find username/email input field")
            
            await username_field.fill(self.username)
            print("Username entered")
            
            # Find and fill password field
            password_selectors = ['input[name="password"]', 'input[type="password"]', '#password']
            
            password_field = None
            for selector in password_selectors:
                try:
                    password_field = await self.page.wait_for_selector(selector, timeout=5000)
                    print(f"Found password field with selector: {selector}")
                    break
                except:
                    continue
            
            if not password_field:
                raise Exception("Could not find password input field")
            
            await password_field.fill(self.password)
            print("Password entered")
            await self.take_screenshot("03_credentials_entered")
            
            # Find and click login button
            login_button_selectors = [
                'button[type="submit"]', 'input[type="submit"]', 'button:has-text("Sign In")',
                'button:has-text("Log In")', 'button:has-text("Login")', 'button:has-text("Continue")',
                '.login-button', '#login-button'
            ]
            
            login_button = None
            for selector in login_button_selectors:
                try:
                    login_button = await self.page.wait_for_selector(selector, timeout=5000)
                    print(f"Found login button with selector: {selector}")
                    break
                except:
                    continue
            
            if not login_button:
                await password_field.press('Enter')
                print("Pressed Enter on password field")
            else:
                await login_button.click()
                print("Clicked login button")
            
            await self.wait_for_page_load()
            await self.take_screenshot("04_after_login_attempt")
            
            # Handle 2FA if required
            await self.handle_2fa()
            print("Login completed successfully")
            
        except Exception as e:
            print(f"Error during login: {e}")
            await self.take_screenshot("error_login")
            raise
    
    async def handle_2fa(self):
        """Handle 2FA if required"""
        print("Checking for 2FA...")
        
        try:
            # First, take a screenshot to see what we're working with
            await self.take_screenshot("05a_2fa_page_debug")
            
            # Look for MFA-specific indicators first
            mfa_indicators = [
                '*:has-text("MFA")', '*:has-text("Enter your MFA code")', 
                '*:has-text("Multi-factor")', '*:has-text("Authentication")',
                '*:has-text("Verification code")', '*:has-text("Enter code")'
            ]
            
            mfa_section = None
            for selector in mfa_indicators:
                try:
                    mfa_section = await self.page.wait_for_selector(selector, timeout=2000)
                    if mfa_section:
                        print(f"Found MFA section: {selector}")
                        break
                except:
                    continue
            
            # Advanced digit box detection
            digit_boxes = await self.detect_digit_boxes()
            
            if len(digit_boxes) >= 6:
                print(f"🎯 Using digit boxes method with {len(digit_boxes)} boxes")
                code_field = "digit_boxes"
                self.detected_digit_boxes = digit_boxes
            else:
                # Look for single 2FA field as fallback
                print("🔍 Looking for single 2FA field as fallback...")
                twofa_selectors = [
                    'input[name*="code"]', 'input[placeholder*="code" i]', 'input[placeholder*="authenticator" i]',
                    'input[maxlength="6"]', 'input[maxlength="8"]', '.two-factor', '.mfa', '#code', '#mfa-code'
                ]
                
                code_field = None
                for selector in twofa_selectors:
                    try:
                        code_field = await self.page.wait_for_selector(selector, timeout=5000)
                        print(f"Found single 2FA field with selector: {selector}")
                        break
                    except:
                        continue
            
            if code_field:
                print("2FA required")
                await self.take_screenshot("05_2fa_required")
                
                if self.auth_code:
                    if code_field == "digit_boxes":
                        success = await self.enter_2fa_code_digit_boxes_improved()
                    else:
                        success = await self.enter_2fa_code_with_retries(code_field)
                    
                    if success:
                        print("✅ 2FA code successfully entered and verified")
                    else:
                        print("❌ Failed to enter 2FA code after retries")
                        raise Exception("2FA code entry failed")
                else:
                    print("⚠️  2FA required but AUTH_CODE not provided in .env")
                    print("Please manually enter the 2FA code in the browser")
                    await asyncio.sleep(30)
            else:
                print("No 2FA required")
                
        except Exception as e:
            print(f"Error handling 2FA: {e}")
            await self.take_screenshot("error_2fa")
            raise
    
    async def detect_digit_boxes(self):
        """Advanced digit box detection with proper ordering"""
        print("🔍 Advanced digit box detection...")
        
        # Look for ALL input elements on the page and analyze them
        all_inputs = await self.page.query_selector_all('input')
        print(f"Found {len(all_inputs)} total input elements")
        
        digit_boxes_with_positions = []
        
        for i, input_elem in enumerate(all_inputs):
            try:
                input_info = await self.page.evaluate('''(element) => {
                    const rect = element.getBoundingClientRect();
                    const computedStyle = window.getComputedStyle(element);
                    return {
                        tagName: element.tagName,
                        type: element.type || 'text',
                        maxLength: element.maxLength,
                        className: element.className,
                        id: element.id,
                        placeholder: element.placeholder,
                        value: element.value,
                        visible: rect.width > 0 && rect.height > 0 && computedStyle.display !== 'none' && computedStyle.visibility !== 'hidden',
                        rect: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
                        inputMode: element.inputMode,
                        pattern: element.pattern,
                        autocomplete: element.autocomplete
                    };
                }''', input_elem)
                
                print(f"Input {i+1}: {input_info}")
                
                # Enhanced detection criteria for digit boxes
                is_digit_box = (
                    input_info['visible'] and 
                    (
                        # Traditional maxLength=1 check
                        input_info['maxLength'] == 1 or
                        # Small width boxes (likely single digit)
                        (input_info['rect']['width'] > 0 and input_info['rect']['width'] <= 80) or
                        # Look for numeric input patterns
                        input_info['inputMode'] == 'numeric' or
                        # Look for pattern attributes that suggest digits
                        (input_info['pattern'] and '[0-9]' in input_info['pattern']) or
                        # Check for MFA/OTP specific classes or IDs
                        (input_info['className'] and any(term in input_info['className'].lower() for term in ['mfa', 'otp', 'code', 'digit', 'pin'])) or
                        (input_info['id'] and any(term in input_info['id'].lower() for term in ['mfa', 'otp', 'code', 'digit', 'pin'])) or
                        # Square-ish boxes that are likely digit inputs
                        (input_info['rect']['width'] > 20 and input_info['rect']['width'] < 100 and 
                         abs(input_info['rect']['width'] - input_info['rect']['height']) < 20)
                    )
                )
                
                if is_digit_box:
                    digit_boxes_with_positions.append({
                        'element': input_elem,
                        'x': input_info['rect']['x'],
                        'y': input_info['rect']['y'],
                        'info': input_info
                    })
                    print(f"  ✅ This looks like a digit box! Position: ({input_info['rect']['x']}, {input_info['rect']['y']})")
                    
            except Exception as e:
                print(f"Error analyzing input {i+1}: {e}")
        
        # Sort digit boxes by position (left to right, top to bottom)
        digit_boxes_with_positions.sort(key=lambda box: (box['y'], box['x']))
        
        # Extract just the elements in order
        ordered_digit_boxes = [box['element'] for box in digit_boxes_with_positions]
        
        print(f"Found {len(ordered_digit_boxes)} digit boxes in correct order")
        for i, box_info in enumerate(digit_boxes_with_positions):
            print(f"  Box {i+1}: position ({box_info['x']:.0f}, {box_info['y']:.0f})")
        
        return ordered_digit_boxes
    
    async def enter_2fa_code_digit_boxes_improved(self, max_retries=3):
        """Improved 2FA code entry for digit boxes with better timing and focus handling"""
        for attempt in range(max_retries):
            try:
                print(f"🔐 2FA digit boxes attempt {attempt + 1}/{max_retries}")
                
                # Generate fresh code for each attempt 
                twofa_code = self.get_2fa_code()
                if not twofa_code:
                    print("⚠️  Could not generate 2FA code")
                    continue
                    
                print(f"Generated TOTP code: {twofa_code} (length: {len(twofa_code)})")
                
                # Use the detected digit boxes
                digit_boxes = self.detected_digit_boxes
                if len(digit_boxes) < len(twofa_code):
                    print(f"⚠️  Found {len(digit_boxes)} boxes but need {len(twofa_code)}")
                    # Try to re-detect
                    digit_boxes = await self.detect_digit_boxes()
                    if len(digit_boxes) < len(twofa_code):
                        print(f"⚠️  Still insufficient boxes after re-detection")
                        continue
                    self.detected_digit_boxes = digit_boxes
                
                print(f"Entering code {twofa_code} into {len(digit_boxes)} boxes...")
                
                # Clear all boxes first with proper focus handling
                for i, box in enumerate(digit_boxes[:len(twofa_code)]):
                    try:
                        await box.focus()
                        await asyncio.sleep(0.1)
                        await box.fill('')
                        await asyncio.sleep(0.1)
                        print(f"Cleared box {i + 1}")
                    except Exception as e:
                        print(f"Error clearing box {i + 1}: {e}")
                
                await asyncio.sleep(0.5)  # Brief pause after clearing
                
                # Enter each digit with improved focus and validation
                all_entered_successfully = True
                for i, digit in enumerate(twofa_code):
                    if i < len(digit_boxes):
                        box = digit_boxes[i]
                        print(f"Entering digit '{digit}' in box {i + 1}...")
                        
                        success = await self.enter_digit_in_box(box, digit, i + 1)
                        if not success:
                            print(f"❌ Failed to enter digit '{digit}' in box {i + 1}")
                            all_entered_successfully = False
                            break
                        
                        await asyncio.sleep(0.2)  # Small pause between digits
                
                if not all_entered_successfully:
                    print(f"❌ Failed to enter all digits on attempt {attempt + 1}")
                    if attempt < max_retries - 1:
                        print("Retrying with fresh approach...")
                        await asyncio.sleep(3)  # Longer wait before retry
                        continue
                
                # Verify all digits were entered correctly
                await asyncio.sleep(0.5)
                entered_code = await self.verify_entered_code(digit_boxes, twofa_code)
                
                if entered_code == twofa_code:
                    print(f"✅ Successfully entered 2FA code: {twofa_code}")
                    await self.take_screenshot(f"05b_2fa_entered_improved_attempt_{attempt + 1}")
                    
                    # Wait for auto-submission
                    success = await self.submit_2fa_code(None)
                    if success:
                        return True
                    else:
                        print(f"Submission failed on attempt {attempt + 1}")
                        if attempt < max_retries - 1:
                            print("Retrying with new code...")
                            await asyncio.sleep(3)
                        continue
                else:
                    print(f"❌ Code verification failed! Expected: '{twofa_code}', Got: '{entered_code}'")
                    await self.take_screenshot(f"05c_2fa_verification_failed_attempt_{attempt + 1}")
                    
                    if attempt < max_retries - 1:
                        print("Retrying with new approach...")
                        await asyncio.sleep(3)
                    
            except Exception as e:
                print(f"Error on improved 2FA attempt {attempt + 1}: {e}")
                await self.take_screenshot(f"error_2fa_improved_attempt_{attempt + 1}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(3)
        
        return False
    
    async def enter_digit_in_box(self, box, digit, box_number):
        """Enter a single digit in a box with multiple fallback methods"""
        methods = [
            ("click_and_type", self.method_click_and_type),
            ("focus_and_fill", self.method_focus_and_fill),
            ("javascript_direct", self.method_javascript_direct),
            ("keyboard_simulation", self.method_keyboard_simulation)
        ]
        
        for method_name, method_func in methods:
            try:
                print(f"  Trying {method_name} for digit '{digit}' in box {box_number}...")
                success = await method_func(box, digit)
                if success:
                    print(f"  ✅ {method_name} worked for digit '{digit}' in box {box_number}")
                    return True
                else:
                    print(f"  ❌ {method_name} failed for box {box_number}")
            except Exception as e:
                print(f"  ❌ {method_name} threw error for box {box_number}: {e}")
        
        return False
    
    async def method_click_and_type(self, box, digit):
        """Method 1: Click and type"""
        await box.click()
        await asyncio.sleep(0.1)
        await box.type(digit, delay=50)
        await asyncio.sleep(0.1)
        value = await box.input_value()
        return value == digit
    
    async def method_focus_and_fill(self, box, digit):
        """Method 2: Focus and fill"""
        await box.focus()
        await asyncio.sleep(0.1)
        await box.fill('')
        await box.fill(digit)
        await asyncio.sleep(0.1)
        value = await box.input_value()
        return value == digit
    
    async def method_javascript_direct(self, box, digit):
        """Method 3: Direct JavaScript manipulation"""
        await self.page.evaluate(f'''
            (element) => {{
                element.focus();
                element.value = '';
                element.value = '{digit}';
                element.dispatchEvent(new Event('input', {{ bubbles: true }}));
                element.dispatchEvent(new Event('change', {{ bubbles: true }}));
                element.dispatchEvent(new Event('keyup', {{ bubbles: true }}));
            }}
        ''', box)
        await asyncio.sleep(0.1)
        value = await box.input_value()
        return value == digit
    
    async def method_keyboard_simulation(self, box, digit):
        """Method 4: Keyboard simulation with clearing"""
        await box.focus()
        await asyncio.sleep(0.1)
        await box.press('Control+a')
        await box.press('Delete')
        await asyncio.sleep(0.1)
        await box.press(digit)
        await asyncio.sleep(0.1)
        value = await box.input_value()
        return value == digit
    
    async def verify_entered_code(self, digit_boxes, expected_code):
        """Verify that the entered code matches the expected code"""
        entered_digits = []
        for i in range(len(expected_code)):
            if i < len(digit_boxes):
                try:
                    value = await digit_boxes[i].input_value()
                    entered_digits.append(value)
                    print(f"Box {i + 1} contains: '{value}'")
                except Exception as e:
                    print(f"Error reading box {i + 1}: {e}")
                    entered_digits.append('')
        
        entered_code = ''.join(entered_digits)
        print(f"Final verification - Entered: '{entered_code}', Expected: '{expected_code}'")
        return entered_code
            
    async def enter_2fa_code_digit_boxes(self, max_retries=2):
        """Enter 2FA code into individual digit input boxes"""
        for attempt in range(max_retries):
            try:
                print(f"2FA digit boxes attempt {attempt + 1}/{max_retries}")
                
                if attempt > 0:
                    print("Waiting for fresh TOTP window...")
                    await asyncio.sleep(2)
                
                twofa_code = self.get_2fa_code()
                if not twofa_code:
                    print("⚠️  Could not generate 2FA code")
                    continue
                    
                print(f"Generated TOTP code: {twofa_code} (length: {len(twofa_code)})")
                
                # Use the digit boxes we already detected
                if not hasattr(self, 'detected_digit_boxes'):
                    print("⚠️  No detected digit boxes found, trying to re-detect...")
                    # Try to re-detect in case they loaded dynamically
                    await asyncio.sleep(1)
                    all_inputs = await self.page.query_selector_all('input')
                    digit_boxes = []
                    for input_elem in all_inputs:
                        try:
                            input_info = await self.page.evaluate('''(element) => {
                                const rect = element.getBoundingClientRect();
                                return {
                                    maxLength: element.maxLength,
                                    visible: rect.width > 0 && rect.height > 0,
                                    width: rect.width
                                };
                            }''', input_elem)
                            if input_info['visible'] and (input_info['maxLength'] == 1 or 
                                                        (input_info['maxLength'] == -1 and input_info['width'] < 60)):
                                digit_boxes.append(input_elem)
                        except:
                            continue
                    if len(digit_boxes) < 6:
                        print(f"⚠️  Still no digit boxes found after re-detection")
                        continue
                    self.detected_digit_boxes = digit_boxes
                    
                digit_boxes = self.detected_digit_boxes
                if len(digit_boxes) < len(twofa_code):
                    print(f"⚠️  Found {len(digit_boxes)} boxes but need {len(twofa_code)}")
                    continue
                
                print(f"Entering code {twofa_code} into {len(digit_boxes)} individual boxes...")
                
                # Clear all boxes first
                for i, box in enumerate(digit_boxes[:len(twofa_code)]):
                    try:
                        await box.click()
                        await box.fill('')
                        print(f"Cleared box {i + 1}")
                        await asyncio.sleep(0.1)
                    except Exception as e:
                        print(f"Error clearing box {i + 1}: {e}")
                
                # Enter each digit with multiple methods
                for i, digit in enumerate(twofa_code):
                    if i < len(digit_boxes):
                        box = digit_boxes[i]
                        print(f"Entering digit '{digit}' in box {i + 1}...")
                        
                        success = False
                        
                        # Method 1: Standard fill
                        try:
                            await box.click()
                            await asyncio.sleep(0.1)
                            await box.fill(digit)
                            value = await box.input_value()
                            if value == digit:
                                print(f"✅ Method 1 (fill) worked for digit '{digit}' in box {i + 1}")
                                success = True
                            else:
                                print(f"Method 1 failed: expected '{digit}', got '{value}'")
                        except Exception as e:
                            print(f"Method 1 (fill) failed for box {i + 1}: {e}")
                        
                        # Method 2: Type with clear
                        if not success:
                            try:
                                await box.click()
                                await box.press('Control+a')
                                await box.press('Delete')
                                await box.type(digit)
                                value = await box.input_value()
                                if value == digit:
                                    print(f"✅ Method 2 (type) worked for digit '{digit}' in box {i + 1}")
                                    success = True
                                else:
                                    print(f"Method 2 failed: expected '{digit}', got '{value}'")
                            except Exception as e:
                                print(f"Method 2 (type) failed for box {i + 1}: {e}")
                        
                        # Method 3: JavaScript direct value setting
                        if not success:
                            try:
                                await self.page.evaluate(f'''
                                    (element) => {{
                                        element.focus();
                                        element.value = '{digit}';
                                        element.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                        element.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                    }}
                                ''', box)
                                await asyncio.sleep(0.1)
                                value = await box.input_value()
                                if value == digit:
                                    print(f"✅ Method 3 (JavaScript) worked for digit '{digit}' in box {i + 1}")
                                    success = True
                                else:
                                    print(f"Method 3 failed: expected '{digit}', got '{value}'")
                            except Exception as e:
                                print(f"Method 3 (JavaScript) failed for box {i + 1}: {e}")
                        
                        if not success:
                            print(f"❌ All methods failed for digit '{digit}' in box {i + 1}")
                        
                        await asyncio.sleep(0.2)
                
                # Verify all digits were entered
                print("Verifying entered digits...")
                entered_digits = []
                for i in range(len(twofa_code)):
                    if i < len(digit_boxes):
                        try:
                            value = await digit_boxes[i].input_value()
                            entered_digits.append(value)
                            print(f"Box {i + 1} contains: '{value}'")
                        except Exception as e:
                            print(f"Error reading box {i + 1}: {e}")
                            entered_digits.append('')
                
                entered_code = ''.join(entered_digits)
                print(f"Final verification - Entered: '{entered_code}', Expected: '{twofa_code}'")
                
                if entered_code == twofa_code:
                    print(f"✅ Successfully entered 2FA code in digit boxes: {twofa_code}")
                    await self.take_screenshot(f"05b_2fa_entered_digit_boxes_attempt_{attempt + 1}")
                    
                    # Wait for auto-submission or navigation
                    success = await self.submit_2fa_code(None)  # Pass None since we don't have a single field
                    if success:
                        return True
                    else:
                        print(f"Submission failed on attempt {attempt + 1}")
                        if attempt < max_retries - 1:
                            print("Retrying with new code...")
                            await asyncio.sleep(2)
                        continue
                else:
                    print(f"❌ Code mismatch! Expected: '{twofa_code}', Got: '{entered_code}'")
                    await self.take_screenshot(f"05c_2fa_digit_boxes_failed_attempt_{attempt + 1}")
                    
                    if attempt < max_retries - 1:
                        print("Retrying with new approach...")
                        await asyncio.sleep(2)
                    
            except Exception as e:
                print(f"Error on digit boxes 2FA attempt {attempt + 1}: {e}")
                await self.take_screenshot(f"error_2fa_digit_boxes_attempt_{attempt + 1}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
        
        return False

    async def enter_2fa_code_with_retries(self, code_field, max_retries=2):
        """Enter 2FA code with verification and retries"""
        for attempt in range(max_retries):
            try:
                print(f"2FA attempt {attempt + 1}/{max_retries}")
                
                if attempt > 0:
                    print("Waiting for fresh TOTP window...")
                    await asyncio.sleep(2)
                
                twofa_code = self.get_2fa_code()
                if not twofa_code:
                    print("⚠️  Could not generate 2FA code")
                    continue
                    
                print(f"Generated TOTP code: {twofa_code} (length: {len(twofa_code)})")
                
                # Get fresh field reference on retry
                if attempt > 0:
                    try:
                        code_field = await self.page.wait_for_selector('input[name*="code"]', timeout=5000)
                    except:
                        continue
                
                # Clear and enter code
                await code_field.click()
                await code_field.fill('')
                await asyncio.sleep(0.5)
                await code_field.focus()
                await asyncio.sleep(0.5)
                
                # Clear thoroughly
                await code_field.press('Control+a')
                await code_field.press('Delete')
                await asyncio.sleep(0.3)
                
                for _ in range(10):
                    await code_field.press('Backspace')
                await asyncio.sleep(0.3)
                
                print(f"Typing 2FA code: {twofa_code}")
                
                # Try different methods in order of preference
                success = False
                
                if attempt == 0:
                    # Method 1: Simple fill() - usually most reliable
                    print("Method 1: Using fill() method...")
                    try:
                        await code_field.fill(twofa_code)
                        await asyncio.sleep(0.5)
                        entered_value = await code_field.input_value()
                        if entered_value == twofa_code:
                            print(f"✅ Successfully filled 2FA code: {twofa_code}")
                            success = True
                    except Exception as e:
                        print(f"Fill method failed: {e}")
                
                if not success:
                    # Method 2: JavaScript injection 
                    print("Method 2: Using JavaScript injection...")
                    try:
                        await self.page.evaluate(f"""
                            const field = document.querySelector('input[name*="code"]');
                            if (field) {{
                                field.focus();
                                field.value = '';
                                field.value = '{twofa_code}';
                                field.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                field.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                field.dispatchEvent(new Event('keyup', {{ bubbles: true }}));
                            }}
                        """)
                        await asyncio.sleep(0.5)
                        entered_value = await code_field.input_value()
                        if entered_value == twofa_code:
                            print(f"✅ Successfully injected 2FA code: {twofa_code}")
                            success = True
                    except Exception as e:
                        print(f"JavaScript injection failed: {e}")
                
                if not success:
                    # Method 3: Character by character (last resort)
                    print("Method 3: Character by character entry...")
                    try:
                        for i, char in enumerate(twofa_code):
                            await code_field.type(char, delay=100)  # Add delay between characters
                            await asyncio.sleep(0.1)
                        
                        await asyncio.sleep(0.3)
                        entered_value = await code_field.input_value()
                        if entered_value == twofa_code:
                            print(f"✅ Successfully typed 2FA code character by character: {twofa_code}")
                            success = True
                    except Exception as e:
                        print(f"Character-by-character entry failed: {e}")
                
                # Verify code was entered
                entered_value = await code_field.input_value()
                print(f"Field value after entry: '{entered_value}'")
                
                if entered_value == twofa_code:
                    print(f"✅ Successfully entered complete 2FA code: {twofa_code}")
                    await self.take_screenshot(f"05b_2fa_entered_attempt_{attempt + 1}")
                    
                    success = await self.submit_2fa_code(code_field)
                    if success:
                        return True
                    else:
                        print(f"Submission failed on attempt {attempt + 1}")
                        if attempt < max_retries - 1:
                            print("Retrying with new code...")
                            await asyncio.sleep(2)
                        continue
                else:
                    print(f"❌ Code mismatch! Expected: '{twofa_code}', Got: '{entered_value}'")
                    await self.take_screenshot(f"05c_2fa_entry_failed_attempt_{attempt + 1}")
                    
                    if attempt < max_retries - 1:
                        print("Retrying with new approach...")
                        await asyncio.sleep(2)
                    
            except Exception as e:
                print(f"Error on 2FA attempt {attempt + 1}: {e}")
                await self.take_screenshot(f"error_2fa_attempt_{attempt + 1}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
                    
        return False
        
    async def submit_2fa_code(self, code_field):
        """Wait for auto-submission after 2FA code entry"""
        try:
            print("Waiting for 2FA auto-submission...")
            current_url = self.page.url
            print(f"Current 2FA page URL: {current_url}")
            
            try:
                await self.page.wait_for_url(lambda url: url != current_url, timeout=15000)
                new_url = self.page.url
                print(f"✅ URL changed after 2FA: {new_url}")
                
                if any(keyword in new_url.lower() for keyword in ['dashboard', 'overview', 'home', 'app.alpaca']):
                    print("✅ Successfully navigated to dashboard/overview after 2FA")
                else:
                    print(f"Navigated to: {new_url}")
                
            except Exception as nav_error:
                print(f"No URL change detected: {nav_error}")
                await self.take_screenshot("06_after_2fa_wait")
                
                # Check if still on 2FA page (works for both single field and digit boxes)
                try:
                    still_on_2fa = await self.page.wait_for_selector('input[name*="code"], input[maxlength="1"]', timeout=2000)
                    if still_on_2fa:
                        print("Still on 2FA page - auto-submission may have failed")
                        return False
                except:
                    print("No longer on 2FA page - continuing")
                    pass
            
            await self.take_screenshot("06_after_2fa_success")
            print("✅ 2FA process completed successfully")
            return True
            
        except Exception as e:
            print(f"Error waiting for 2FA auto-submission: {e}")
            await self.take_screenshot("error_2fa_submission")
            return False
    
    async def check_and_switch_to_live_account(self):
        """Check if we're on Live account, switch from Paper if needed"""
        print("Checking account type (Live vs Paper)...")
        
        try:
            await self.wait_for_page_load()
            await self.take_screenshot("07_dashboard")
            
            # Detect current account type
            current_account_type = await self.detect_current_account_type_from_ui()
            
            if current_account_type == "live":
                print("✅ Already on Live Trading account")
                return
            elif current_account_type == "paper":
                print("📄 Currently on Paper Trading account - need to switch")
            else:
                print("⚠️  Could not clearly determine current account type - will attempt to find dropdown")
            
            # Find the account selector in top-left corner
            account_selector_patterns = [
                '*:has-text("Paper"):has-text("PA3UL3Z7QQ1Y")',
                '*:has-text("Live"):has-text("856092358")',
                '*:has-text("Paper") button', '*:has-text("Live") button',
                'button:has-text("Paper")', 'button:has-text("Live")',
                '*:has-text("PA3UL3Z7QQ1Y")', '*:has-text("856092358")'
            ]
            
            dropdown_trigger = None
            for pattern in account_selector_patterns:
                try:
                    elements = await self.page.query_selector_all(pattern)
                    for element in elements:
                        bounding_box = await element.bounding_box()
                        if bounding_box and bounding_box['y'] < 200 and bounding_box['x'] < 300:
                            text = await element.inner_text()
                            print(f"Found top-left account selector: '{text.strip()}' at position ({bounding_box['x']}, {bounding_box['y']})")
                            dropdown_trigger = element
                            break
                    if dropdown_trigger:
                        break
                except Exception as e:
                    print(f"Error checking pattern {pattern}: {e}")
                    continue
            
            if dropdown_trigger:
                print("Attempting to open account dropdown...")
                await dropdown_trigger.click()
                await asyncio.sleep(2)
                await self.take_screenshot("08_account_dropdown")
                
                await self.select_live_account_option()
            else:
                print("⚠️  Could not find account dropdown trigger")
                await self.take_screenshot("error_no_dropdown_trigger")
            
        except Exception as e:
            print(f"Error checking/switching account type: {e}")
            await self.take_screenshot("error_account_switch")
    
    async def detect_current_account_type_from_ui(self):
        """Detect which account type is currently active"""
        try:
            # Check for Live account indicator in top-left
            live_indicators = [
                '*:has-text("Live"):has-text("856092358")',
                '*:has-text("Live 856092358")'
            ]
            
            for selector in live_indicators:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        bounding_box = await element.bounding_box()
                        if bounding_box and bounding_box['y'] < 200 and bounding_box['x'] < 300:
                            print("Found Live account indicator in top-left")
                            return "live"
                except:
                    continue
            
            # Check for Paper account indicator in top-left
            paper_indicators = [
                '*:has-text("Paper"):has-text("PA3UL3Z7QQ1Y")',
                '*:has-text("Paper PA3UL3Z7QQ1Y")'
            ]
            
            for selector in paper_indicators:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        bounding_box = await element.bounding_box()
                        if bounding_box and bounding_box['y'] < 200 and bounding_box['x'] < 300:
                            print("Found Paper account indicator in top-left")
                            return "paper"
                except:
                    continue
            
            # Fallback: check for Paper Trading banner
            try:
                banner = await self.page.query_selector('*:has-text("You are on Paper Trading")')
                if banner:
                    print("Found 'You are on Paper Trading' banner")
                    return "paper"
            except:
                pass
            
            return "unknown"
            
        except Exception as e:
            print(f"Error detecting current account type: {e}")
            return "unknown"
    
    async def select_live_account_option(self):
        """Select Live account option from opened dropdown"""
        try:
            await asyncio.sleep(1)
            
            # Look for Live account option with account number
            live_selectors = [
                '*:has-text("Live"):has-text("856092358")', '*:has-text("Live 856092358")',
                '*:has-text("Live")', 'button:has-text("Live")', '[role="option"]:has-text("Live")',
                '[role="menuitem"]:has-text("Live")', '.option:has-text("Live")', '.dropdown-item:has-text("Live")'
            ]
            
            live_option = None
            for selector in live_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        text = await element.inner_text()
                        if 'live' in text.lower() and 'paper' not in text.lower():
                            is_visible = await element.is_visible()
                            if is_visible:
                                if '856092358' in text:
                                    print(f"Found specific Live account option: '{text.strip()}'")
                                    live_option = element
                                    break
                                elif not live_option:
                                    print(f"Found Live option: '{text.strip()}'")
                                    live_option = element
                    if live_option and '856092358' in (await live_option.inner_text()):
                        break
                except Exception as e:
                    print(f"Error with selector {selector}: {e}")
                    continue
            
            if live_option:
                option_text = await live_option.inner_text()
                print(f"Clicking Live account option: '{option_text.strip()}'")
                await live_option.click()
                await self.wait_for_page_load()
                await self.take_screenshot("09_switched_to_live")
                
                await asyncio.sleep(2)
                new_account_type = await self.detect_current_account_type_from_ui()
                if new_account_type == "live":
                    print("✅ Successfully switched to Live Trading account")
                else:
                    print("⚠️  Switch attempt completed but verification unclear")
            else:
                print("⚠️  Could not find Live account option in dropdown")
                await self.take_screenshot("error_no_live_option")
                
        except Exception as e:
            print(f"Error selecting live account option: {e}")
            await self.take_screenshot("error_selecting_live")
    
    async def navigate_to_transfer_page(self):
        """Navigate to Funds → Transfer → Deposit → ACH Select"""
        print("Navigating to transfer page via Funds menu...")
        
        try:
            await self.check_and_switch_to_live_account()
            await self.click_funds_menu()
            await self.click_transfer_submenu()
            await self.click_deposit_option()
            await self.click_ach_select_button()
            print("✅ Successfully navigated to ACH deposit setup")
                
        except Exception as e:
            print(f"Error navigating to transfer page: {e}")
            await self.take_screenshot("error_transfer_navigation")
            raise
    
    async def click_funds_menu(self):
        """Step 1: Click on Funds in left sidebar to expand submenu"""
        print("Step 1: Clicking Funds in left sidebar...")
        
        try:
            funds_selectors = [
                'nav *:has-text("Funds")', '[class*="sidebar"] *:has-text("Funds")',
                '[class*="menu"] *:has-text("Funds")', '*:has-text("Funds")', 'a:has-text("Funds")'
            ]
            
            funds_link = None
            for selector in funds_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        bounding_box = await element.bounding_box()
                        if bounding_box and bounding_box['x'] < 300:
                            text = await element.inner_text()
                            if 'funds' in text.lower():
                                print(f"Found Funds menu in sidebar: '{text.strip()}'")
                                funds_link = element
                                break
                    if funds_link:
                        break
                except:
                    continue
            
            if funds_link:
                await funds_link.click()
                await asyncio.sleep(1)
                await self.take_screenshot("10_funds_expanded")
                print("✅ Funds menu expanded")
            else:
                print("⚠️  Could not find Funds link in sidebar")
                await self.take_screenshot("error_no_funds_link")
                raise Exception("Funds menu not found")
                
        except Exception as e:
            print(f"Error clicking Funds menu: {e}")
            await self.take_screenshot("error_funds_click")
            raise
    
    async def click_transfer_submenu(self):
        """Step 2: Click on Transfer in the expanded Funds submenu"""
        print("Step 2: Clicking Transfer in submenu...")
        
        try:
            transfer_selectors = ['*:has-text("Transfer")', 'a:has-text("Transfer")', '[href*="transfer"]']
            
            transfer_link = None
            for selector in transfer_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        bounding_box = await element.bounding_box()
                        if bounding_box and bounding_box['x'] < 300:
                            text = await element.inner_text()
                            if 'transfer' in text.lower() and text.strip().lower() == 'transfer':
                                print(f"Found Transfer submenu item: '{text.strip()}'")
                                transfer_link = element
                                break
                    if transfer_link:
                        break
                except:
                    continue
            
            if transfer_link:
                await transfer_link.click()
                await self.wait_for_page_load()
                await self.take_screenshot("11_transfer_page")
                print("✅ Navigated to Transfer page")
            else:
                print("⚠️  Could not find Transfer submenu item")
                await self.take_screenshot("error_no_transfer_submenu")
                raise Exception("Transfer submenu not found")
                
        except Exception as e:
            print(f"Error clicking Transfer submenu: {e}")
            await self.take_screenshot("error_transfer_submenu_click")
            raise
    
    async def click_deposit_option(self):
        """Step 3: Click on Deposit option on Transfer Funds page"""
        print("Step 3: Clicking Deposit option...")
        
        try:
            deposit_selectors = [
                'button:has-text("Deposit")', '*:has-text("Deposit")',
                '[class*="deposit"]', 'div:has-text("Deposit")'
            ]
            
            deposit_element = None
            for selector in deposit_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        text = await element.inner_text()
                        if text.strip().lower() == 'deposit':
                            print(f"Found Deposit option: '{text.strip()}'")
                            deposit_element = element
                            break
                    if deposit_element:
                        break
                except:
                    continue
            
            if deposit_element:
                await deposit_element.click()
                await self.wait_for_page_load()
                await self.take_screenshot("12_deposit_page")
                print("✅ Navigated to Deposit page")
            else:
                print("⚠️  Could not find Deposit option")
                await self.take_screenshot("error_no_deposit_option")
                raise Exception("Deposit option not found")
                
        except Exception as e:
            print(f"Error clicking deposit option: {e}")
            await self.take_screenshot("error_deposit_click")
            raise
    
    async def click_ach_select_button(self):
        """Step 4: Click Select button for Direct Bank Transfer (ACH)"""
        print("Step 4: Clicking Select button for ACH...")
        
        try:
            # Find the ACH option section
            ach_selectors = [
                '*:has-text("Direct Bank Transfer (ACH)")',
                '*:has-text("Direct Bank Transfer")',
                '*:has-text("ACH")'
            ]
            
            ach_section = None
            for selector in ach_selectors:
                try:
                    elements = await self.page.query_selector_all(selector)
                    for element in elements:
                        text = await element.inner_text()
                        if 'direct bank transfer' in text.lower() and 'ach' in text.lower():
                            print(f"Found ACH section: '{text.strip()}'")
                            ach_section = element
                            break
                    if ach_section:
                        break
                except:
                    continue
            
            if ach_section:
                # Find the Select button
                select_selectors = ['button:has-text("Select")', '*:has-text("Select")']
                
                select_button = None
                for selector in select_selectors:
                    try:
                        elements = await self.page.query_selector_all(selector)
                        for element in elements:
                            text = await element.inner_text()
                            if text.strip().lower() == 'select':
                                print(f"Found Select button: '{text.strip()}'")
                                select_button = element
                                break
                        if select_button:
                            break
                    except:
                        continue
                
                if select_button:
                    await select_button.click()
                    await self.wait_for_page_load()
                    await self.take_screenshot("13_ach_selected")
                    print("✅ Successfully clicked ACH Select button - stopping here as requested")
                else:
                    print("⚠️  Could not find Select button for ACH")
                    await self.take_screenshot("error_no_ach_select_button")
                    raise Exception("ACH Select button not found")
            else:
                print("⚠️  Could not find Direct Bank Transfer (ACH) option")
                await self.take_screenshot("error_no_ach_option")
                raise Exception("ACH option not found")
                
        except Exception as e:
            print(f"Error clicking ACH Select button: {e}")
            await self.take_screenshot("error_ach_select_click")
            raise
    
    async def enter_transfer_amount_only(self, transfer_amount):
        """Enter the transfer amount and stop (don't submit)"""
        print(f"Entering transfer amount of ${transfer_amount:,.2f}...")
        
        try:
            # Enter the transfer amount
            await self.enter_transfer_amount(transfer_amount)
            
            print(f"Successfully entered transfer amount: ${transfer_amount:,.2f}")
            print("Stopping here as requested - not submitting transfer")
            
        except Exception as e:
            print(f"Error entering transfer amount: {e}")
            await self.take_screenshot("error_enter_amount")
            raise
    
    async def complete_transfer_flow(self, transfer_amount):
        """Complete the full transfer flow including amount entry and confirmation"""
        print(f"Completing transfer of ${transfer_amount:,.2f}...")
        
        try:
            # Don't re-navigate - we're already on the ACH page
            # Just enter the transfer amount
            await self.enter_transfer_amount(transfer_amount)
            
            # Continue to confirmation
            await self.proceed_to_confirmation()
            
            # 5-second verification pause before submitting
            print("VERIFICATION PAUSE: Review the transfer details above...")
            print("Transfer will proceed in 5 seconds...")
            await asyncio.sleep(5)
            
            # Submit the final transfer
            await self.submit_transfer()
            
            print(f"Transfer of ${transfer_amount:,.2f} completed successfully!")
            
        except Exception as e:
            print(f"Error completing transfer: {e}")
            await self.take_screenshot("error_complete_transfer")
            raise
    
    async def enter_transfer_amount(self, amount):
        """Enter the transfer amount in the form"""
        print(f"Entering transfer amount: ${amount:,.2f}...")
        
        try:
            # Look for amount input field
            amount_selectors = [
                'input[name*="amount"]',
                'input[placeholder*="0.00"]',
                'input[placeholder*="amount"]',
                'input[type="number"]',
                'input[inputmode="decimal"]',
                '.amount-input',
                '#amount'
            ]
            
            amount_field = None
            for selector in amount_selectors:
                try:
                    amount_field = await self.page.wait_for_selector(selector, timeout=5000)
                    if amount_field:
                        print(f"Found amount field: {selector}")
                        break
                except:
                    continue
            
            if amount_field:
                # Clear and enter the amount
                await amount_field.click()
                await amount_field.fill('')
                await asyncio.sleep(0.5)
                await amount_field.fill(str(amount))
                
                # Verify the amount was entered
                entered_value = await amount_field.input_value()
                print(f"✅ Entered amount: ${entered_value}")
                await self.take_screenshot("14_amount_entered")
                
            else:
                print("⚠️  Could not find amount input field")
                await self.take_screenshot("error_no_amount_field")
                raise Exception("Amount input field not found")
            
        except Exception as e:
            print(f"Error entering transfer amount: {e}")
            await self.take_screenshot("error_amount_entry")
            raise
    
    async def proceed_to_confirmation(self):
        """Click Continue/Next to proceed to confirmation screen"""
        print("Proceeding to confirmation...")
        
        try:
            # Wait a moment for the page to update after entering amount
            await asyncio.sleep(2)
            
            # First, let's see all buttons on the page for debugging
            all_buttons = await self.page.query_selector_all('button')
            print(f"Found {len(all_buttons)} total buttons on page")
            
            for i, button in enumerate(all_buttons):
                try:
                    text = await button.inner_text()
                    is_visible = await button.is_visible()
                    print(f"Button {i+1}: '{text}' (visible: {is_visible})")
                except:
                    print(f"Button {i+1}: Could not get text")
            
            # Look for Continue/Next/Review button with expanded selectors
            continue_selectors = [
                'button:has-text("Continue")',
                'button:has-text("Next")',
                'button:has-text("Review")',
                'button:has-text("Proceed")',
                'button:has-text("Submit")',
                'button:has-text("Confirm")',
                'button:has-text("Transfer")',
                'button[type="submit"]',
                'button[class*="primary"]',
                'button[class*="continue"]',
                'input[type="submit"]'
            ]
            
            continue_button = None
            for selector in continue_selectors:
                try:
                    continue_button = await self.page.wait_for_selector(selector, timeout=3000)
                    if continue_button and await continue_button.is_visible():
                        button_text = await continue_button.inner_text()
                        print(f"Found continue button: '{button_text}' using selector: {selector}")
                        break
                except:
                    continue
            
            if continue_button:
                await continue_button.click()
                await self.wait_for_page_load()
                await self.take_screenshot("15_confirmation_screen")
                print("Reached confirmation screen")
            else:
                print("Could not find continue button - checking if we're already on confirmation page")
                await self.take_screenshot("error_no_continue_button")
                
                # Maybe we're already on the confirmation page?
                if 'confirm' in self.page.url.lower() or await self.page.query_selector('*:has-text("Confirm Transfer")'):
                    print("Already on confirmation page - proceeding")
                    await self.take_screenshot("15_confirmation_screen")
                else:
                    raise Exception("Continue button not found and not on confirmation page")
            
        except Exception as e:
            print(f"Error proceeding to confirmation: {e}")
            await self.take_screenshot("error_confirmation_proceed")
            raise
    
    async def submit_transfer(self):
        """Submit the final transfer by clicking Yes"""
        print("Submitting transfer...")
        
        try:
            # Look for the "Yes" button on the confirmation dialog
            submit_selectors = [
                'button:has-text("Yes")',
                'button:has-text("Confirm")',
                'button:has-text("Submit")', 
                'button:has-text("Complete Transfer")',
                'button:has-text("Transfer")',
                'button:has-text("Send")',
                '.confirm-button',
                '.submit-button'
            ]
            
            submit_button = None
            for selector in submit_selectors:
                try:
                    submit_button = await self.page.wait_for_selector(selector, timeout=5000)
                    if submit_button and await submit_button.is_visible():
                        button_text = await submit_button.inner_text()
                        print(f"Found submit button: '{button_text}'")
                        break
                except:
                    continue
            
            if submit_button:
                print("Clicking YES to initiate transfer...")
                await submit_button.click()
                await self.wait_for_page_load()
                await self.take_screenshot("16_transfer_submitted")
                
                # Wait for page to process and check for success/failure
                await asyncio.sleep(3)
                await self.take_screenshot("17_transfer_complete")
                
                # Check for success indicators
                success_indicators = [
                    '*:has-text("Success")',
                    '*:has-text("Transfer completed")',
                    '*:has-text("Transfer successful")',
                    '*:has-text("Deposit initiated")',
                    '*:has-text("Transfer submitted")'
                ]
                
                # Check for error indicators
                error_indicators = [
                    '*:has-text("Error")',
                    '*:has-text("Failed")',
                    '*:has-text("Unable to process")',
                    '*:has-text("Transfer failed")',
                    '*:has-text("Insufficient funds")',
                    '*:has-text("Try again")'
                ]
                
                # Look for success
                found_success = False
                for indicator in success_indicators:
                    try:
                        element = await self.page.query_selector(indicator)
                        if element:
                            text = await element.inner_text()
                            print(f"Found success indicator: '{text}'")
                            found_success = True
                            break
                    except:
                        continue
                
                # Look for errors
                found_error = False
                for indicator in error_indicators:
                    try:
                        element = await self.page.query_selector(indicator)
                        if element:
                            text = await element.inner_text()
                            print(f"Found error indicator: '{text}'")
                            found_error = True
                            break
                    except:
                        continue
                
                # Check current URL and page content for clues
                current_url = self.page.url
                print(f"Current page URL: {current_url}")
                
                if found_error:
                    await self.take_screenshot("18_transfer_error")
                    raise Exception("Transfer failed - error detected on page")
                elif found_success:
                    print("Transfer submitted successfully!")
                else:
                    # No clear success/error - check if we're on a new page
                    print("No clear success/error indicators found")
                    print("Checking page content...")
                    
                    # Look for any indication of what happened
                    page_text = await self.page.text_content('body')
                    if any(word in page_text.lower() for word in ['error', 'failed', 'unable']):
                        print("Page contains error-related text")
                        await self.take_screenshot("18_transfer_error")
                        raise Exception("Transfer may have failed - error text found")
                    elif any(word in page_text.lower() for word in ['success', 'completed', 'initiated']):
                        print("Page contains success-related text")
                        print("Transfer appears successful!")
                    else:
                        print("WARNING: Cannot determine transfer outcome")
                        print("Transfer status unclear - manual verification recommended")
                        
            else:
                print("Could not find submit button")
                await self.take_screenshot("error_no_submit_button")
                raise Exception("Submit button not found")
            
        except Exception as e:
            print(f"Error submitting transfer: {e}")
            await self.take_screenshot("error_transfer_submit")
            raise
    
    async def run(self):
        """Main execution function"""
        try:
            print("🚀 Starting Alpaca Transfer Bot...")
            
            await self.setup_browser()
            await self.navigate_to_alpaca()
            await self.login()
            await self.navigate_to_transfer_page()
            
            print("✅ Successfully completed navigation to ACH deposit setup!")
            print("🏦 Navigated through: Funds → Transfer → Deposit → ACH Select")
            print("🛑 Stopped at ACH selection page as requested")
            
            if not self.headless:
                print("Browser will remain open for manual interaction...")
                print("Press Ctrl+C to close when done")
                try:
                    while True:
                        await asyncio.sleep(1)
                except KeyboardInterrupt:
                    print("Closing browser...")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            await self.take_screenshot("final_error")
        finally:
            await self.cleanup()
    
    async def cleanup(self):
        """Clean up browser resources"""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright'):
                await self.playwright.stop()
            print("Browser cleanup completed")
        except Exception as e:
            print(f"Error during cleanup: {e}")

async def main():
    """Main entry point"""
    try:
        bot = AlpacaTransferBot()
        await bot.run()
    except Exception as e:
        print(f"Fatal error: {e}")

if __name__ == "__main__":
    asyncio.run(main())