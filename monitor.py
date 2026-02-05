from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import os
import time
import datetime
import requests
import json
import csv
import re
from dotenv import load_dotenv

# Load .env
load_dotenv()
EMAIL_ADDRESS = os.getenv('EMAIL_ADDRESS')
PASSWORD = os.getenv('PASSWORD')

CONFIG_FILE = 'config.json'

def load_config():
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return {}

def login_eplus(driver):
    print("Logging in to eplus...")
    login_url = "https://member.eplus.jp/mys/login" # Common login URL
    driver.get(login_url)
    
    try:
        # Wait for email input
        wait = WebDriverWait(driver, 10)
        email_input = wait.until(EC.presence_of_element_located((By.NAME, "loginId")))
        password_input = driver.find_element(By.NAME, "password")
        
        email_input.clear()
        email_input.send_keys(EMAIL_ADDRESS)
        password_input.clear()
        password_input.send_keys(PASSWORD)
        
        login_btn = driver.find_element(By.CLASS_NAME, "btn-login") # Adjust selector if needed
        login_btn.click()
        
        # Wait for login completion (check for specific element or URL change)
        time.sleep(3) 
        print("Login attempt finished.")
        
    except Exception as e:
        print(f"Login failed or already logged in: {e}")

def attempt_purchase(driver, target_name):
    print(f"!!! ATTEMPTING PURCHASE FOR {target_name} !!!")
    
    try:
        wait = WebDriverWait(driver, 5)
        
        # 1. Ticket Count Selection
        # This part depends heavily on the specific page structure
        # Assuming a dropdown or input for count
        try:
            # Look for dropdowns
            selects = driver.find_elements(By.TAG_NAME, "select")
            if selects:
                # Select the first available non-zero option or configured count
                for select in selects:
                    options = select.find_elements(By.TAG_NAME, "option")
                    if len(options) > 1:
                        # Select the last one (max) or specifically '1' or '2'
                        # Here we just try to select index 1 (usually '1枚')
                        select.click()
                        options[1].click() # Select 1 ticket
                        print("Selected 1 ticket.")
                        break
        except Exception as e:
            print(f"Error selecting ticket count: {e}")

        # 2. Click 'Next' or 'Apply'
        # Look for typical buttons
        next_button_keywords = ["申込む", "次へ", "確認", "ログインして", "同意して"]
        
        # Loop through steps
        steps = 0
        while steps < 5: # Limit steps to avoid infinite loop
            steps += 1
            print(f"Purchase Step {steps}...")
            
            # Click primary button
            buttons = driver.find_elements(By.TAG_NAME, "a") + driver.find_elements(By.TAG_NAME, "button")
            clicked = False
            for btn in buttons:
                txt = btn.text.strip()
                if any(k in txt for k in next_button_keywords):
                    try:
                        print(f"Clicking button: {txt}")
                        btn.click()
                        clicked = True
                        time.sleep(1) # Wait for transition
                        break
                    except:
                        pass
            
            if not clicked:
                # Check for inputs if no button found (maybe payment selection)
                pass

            # Check if finished (e.g. "申込み完了" text)
            if "完了" in driver.page_source:
                print("PURCHASE COMPLETED OR SUBMITTED!")
                return True
                
    except Exception as e:
        print(f"Purchase flow error: {e}")
        return False

def check_tickets_speed():
    config = load_config()
    target_tickets = config.get('target_tickets', [])
    target_url = config.get('target_url', "")
    check_interval = config.get('check_interval', 1)
    
    if not target_tickets:
        print("No target tickets.")
        return

    options = Options()
    # options.add_argument('--headless') # Disable headless for speed/debugging in ACT MODE maybe? No, headless is faster usually.
    # But for debugging purchase flow, maybe visible is better? User said "execute it", so I'll keep it headless for now unless it fails.
    # Actually, headless is fine.
    options.add_argument('--headless') 
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--lang=ja-JP')
    options.add_argument('--window-size=1920,1080')
    options.add_argument(f'--user-data-dir={os.getcwd()}/chrome_data')
    
    driver = webdriver.Chrome(options=options)
    
    try:
        # Initial Login
        login_eplus(driver)
        
        print(f"Starting Speed Monitor for: {target_url}")
        
        while True:
            start_time = time.time()
            driver.get(target_url)
            
            # Find tickets
            # This logic needs to be FAST.
            # We look for "Available" indicators associated with target IDs
            
            found_target = False
            
            try:
                # Get all text once or search specifically
                page_source = driver.page_source
                
                # Check availability generally first to avoid complex parsing if nothing is there
                if "空席あり" in page_source or "残りわずか" in page_source or "販売中" in page_source:
                    
                    # Now narrow down
                    articles = driver.find_elements(By.CLASS_NAME, 'block-ticket-article')
                    
                    for article in articles:
                        article_html = article.get_attribute('innerHTML')
                        
                        for target in target_tickets:
                            if target['id'] in article_html and target['auto_reserve']:
                                # This block is for our target
                                
                                # Check availability in this block
                                if "空席あり" in article_html or "残りわずか" in article_html or "販売中" in article_html:
                                    print(f"FOUND AVAILABLE: {target['name']}")
                                    
                                    # Find the button!
                                    # The button usually has class 'btn-ticket-apply' or text '申込む'
                                    try:
                                        # Scope search to this article
                                        apply_btns = article.find_elements(By.XPATH, ".//a[contains(text(), '申込む')]")
                                        if not apply_btns:
                                            apply_btns = article.find_elements(By.CLASS_NAME, "btn-ticket-apply")
                                        
                                        if apply_btns:
                                            # CLICK IMMEDIATELY
                                            apply_btns[0].click()
                                            
                                            # ENTER PURCHASE FLOW
                                            attempt_purchase(driver, target['name'])
                                            found_target = True
                                            break # Stop checking others to focus on buying
                                    except Exception as e:
                                        print(f"Error clicking apply: {e}")
                        
                        if found_target: break
            
            except Exception as e:
                print(f"Loop error: {e}")
            
            if found_target:
                print("Purchase flow finished (success or fail). Waiting a bit.")
                time.sleep(10) # Wait before restarting loop
            
            # Adaptive sleep
            elapsed = time.time() - start_time
            sleep_time = max(0, check_interval - elapsed)
            time.sleep(sleep_time)

    except KeyboardInterrupt:
        print("Stopping...")
    finally:
        driver.quit()

if __name__ == "__main__":
    check_tickets_speed()
