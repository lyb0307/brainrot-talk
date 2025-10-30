#!/usr/bin/env python3
"""
Automated Slack emoji uploader using Selenium
Uploads all character images as custom Slack emojis
"""

import json
import os
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


def setup_driver():
    """Set up Chrome driver with custom certificate."""
    options = webdriver.ChromeOptions()

    # Use existing Chrome profile to avoid re-login
    # Uncomment and modify if you want to use your Chrome profile:
    # options.add_argument("user-data-dir=/Users/liangyibing/Library/Application Support/Google/Chrome")
    # options.add_argument("profile-directory=Default")

    # Keep browser open after script finishes (for debugging)
    options.add_experimental_option("detach", False)

    driver = webdriver.Chrome(options=options)
    return driver


def wait_for_login(driver, workspace_name):
    """Wait for user to manually log in."""
    print(f"\n{'='*60}")
    print("🔐 Please log in to Slack in the browser window")
    print(f"{'='*60}")
    print("\nSteps:")
    print("1. Log in to your Slack workspace")
    print("2. Make sure you're logged in as an admin/owner")
    print("3. Once logged in, press Enter here to continue...")
    input()


def upload_emoji(driver, emoji_name, image_path, workspace_name):
    """Upload a single emoji to Slack."""
    try:
        # Navigate to emoji customization page
        url = f"https://{workspace_name}.slack.com/customize/emoji"
        driver.get(url)

        # Wait for page to load
        time.sleep(1)

        # Click "Add Emoji" button
        try:
            # Try multiple selectors as Slack UI changes
            add_button = None
            selectors = [
                "//button[contains(text(), 'Add Emoji')]",
                "//button[contains(@aria-label, 'Add emoji')]",
                "//a[contains(@href, '/customize/emoji')]",
                "//button[@data-qa='customize_emoji_add_button']"
            ]

            for selector in selectors:
                try:
                    add_button = WebDriverWait(driver, 3).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    break
                except:
                    continue

            if not add_button:
                # If we can't find Add button, might already be on upload form
                pass
            else:
                add_button.click()
                time.sleep(0.5)
        except Exception as e:
            print(f"   ⚠️  Could not find Add button: {e}")

        # Find and fill the file input
        file_input = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
        )
        file_input.send_keys(str(image_path.absolute()))
        time.sleep(0.5)

        # Find and fill the emoji name input
        name_input = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='name'], input[data-qa='customize_emoji_name_input']"))
        )
        name_input.clear()
        name_input.send_keys(emoji_name)
        time.sleep(0.3)

        # Click Save/Upload button
        save_button = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Save') or contains(text(), 'Upload')]"))
        )
        save_button.click()

        # Wait for upload to complete
        time.sleep(1.5)

        return True

    except TimeoutException as e:
        print(f"   ❌ Timeout: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def main():
    """Main function to upload all emojis."""
    # Load emoji mapping
    mapping_file = Path('emoji_mapping.json')
    with open(mapping_file, 'r', encoding='utf-8') as f:
        emojis = json.load(f)

    print(f"📤 Slack Emoji Uploader")
    print(f"{'='*60}")
    print(f"Found {len(emojis)} emojis to upload")

    # Get Slack workspace name
    workspace_name = input("\nEnter your Slack workspace name (e.g., 'mycompany'): ").strip()
    if not workspace_name:
        print("❌ Workspace name is required!")
        return

    # Ask for confirmation
    print(f"\n⚠️  This will upload {len(emojis)} custom emojis to {workspace_name}.slack.com")
    confirm = input("Continue? (yes/no): ").strip().lower()
    if confirm != 'yes':
        print("❌ Cancelled")
        return

    # Setup browser
    print("\n🌐 Starting Chrome browser...")
    driver = setup_driver()

    try:
        # Wait for manual login
        wait_for_login(driver, workspace_name)

        # Upload each emoji
        print(f"\n{'='*60}")
        print("📤 Starting upload...")
        print(f"{'='*60}\n")

        success_count = 0
        skip_count = 0
        fail_count = 0

        for i, emoji in enumerate(emojis, 1):
            emoji_name = emoji['emoji_name']
            filename = emoji['filename']
            character_name = emoji['character_name']

            image_path = Path('character_images') / filename

            if not image_path.exists():
                print(f"{i:2d}. ⏭️  {character_name:<35} (file not found)")
                skip_count += 1
                continue

            print(f"{i:2d}. 📤 {character_name:<35} (:{emoji_name}:) ", end='', flush=True)

            if upload_emoji(driver, emoji_name, image_path, workspace_name):
                print("✅")
                success_count += 1
            else:
                print("❌ Failed")
                fail_count += 1

                # Ask if user wants to continue after failure
                if fail_count <= 3:
                    retry = input("   Continue uploading? (yes/no): ").strip().lower()
                    if retry != 'yes':
                        print("\n⏸️  Upload paused by user")
                        break

            # Small delay between uploads to avoid rate limiting
            time.sleep(0.5)

        # Summary
        print(f"\n{'='*60}")
        print(f"✅ Uploaded: {success_count}")
        print(f"⏭️  Skipped: {skip_count}")
        print(f"❌ Failed: {fail_count}")
        print(f"{'='*60}")

        if success_count > 0:
            print(f"\n🎉 Success! You can now use emojis like :{emojis[0]['emoji_name']}: in Slack")

        print("\n💡 Keeping browser open for 10 seconds so you can verify...")
        time.sleep(10)

    except KeyboardInterrupt:
        print("\n\n⏸️  Upload interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n🔒 Closing browser...")
        driver.quit()


if __name__ == "__main__":
    main()
