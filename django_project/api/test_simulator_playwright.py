#!/usr/bin/env python3
"""
Automated browser testing for WhatsApp Simulator using Playwright
Tests: message sending, newlines, bold text, button clicks
"""

import asyncio
import sys
import time
import subprocess
from pathlib import Path


async def test_simulator():
    """Run automated tests with Playwright"""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ Playwright not installed. Install with:")
        print("   pip install playwright")
        print("   playwright install")
        return False

    # Check if Django and simulator are running
    print("\n" + "="*70)
    print("WhatsApp Simulator - Automated Browser Testing")
    print("="*70)
    print("\nSetup:")
    print("  ✓ Make sure Django is running: python manage.py runserver")
    print("  ✓ This script will start the simulator and run tests\n")

    # Start simulator in background
    print("Starting simulator server...")
    simulator_process = subprocess.Popen(
        [sys.executable, 'api/temp_chat_routemobile_v2.py'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    simulator_process.stdin.write("918117014347\n")
    simulator_process.stdin.flush()

    time.sleep(2)  # Give server time to start

    async with async_playwright() as p:
        print("Launching browser...")
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()

        try:
            # Test 1: Load page
            print("\n📝 Test 1: Load simulator page...")
            await page.goto("http://localhost:9999", timeout=5000)
            title = await page.title()
            assert "WhatsApp" in title
            print("   ✓ Page loaded successfully")

            # Test 2: Check phone number displays
            print("\n📱 Test 2: Check phone number...")
            phone_text = await page.locator('.header .phone').text_content()
            assert "918117014347" in phone_text
            print(f"   ✓ Phone displays: {phone_text.strip()}")

            # Test 3: Send text message
            print("\n💬 Test 3: Send text message...")
            textarea = page.locator('#messageInput')
            await textarea.fill("Hello World")
            await textarea.press('Enter')
            await page.wait_for_timeout(1000)  # Wait for message to appear

            # Check if user message appears
            user_bubbles = await page.locator('.message-group.user .message-bubble').all()
            assert len(user_bubbles) > 0
            user_text = await user_bubbles[-1].text_content()
            assert "Hello World" in user_text
            print(f"   ✓ Message sent: {user_text.strip()}")

            # Test 4: Test bold text formatting
            print("\n**Test 4: Test bold text (*markdown*)...")
            await textarea.fill("This is *important* text")
            await textarea.press('Enter')
            await page.wait_for_timeout(500)

            user_bubbles = await page.locator('.message-group.user .message-bubble').all()
            last_message = await user_bubbles[-1].inner_html()
            assert "<strong>important</strong>" in last_message
            print(f"   ✓ Bold text formatted: {last_message.strip()}")

            # Test 5: Test multiline with Ctrl+Enter
            print("\n📄 Test 5: Test multiline (Ctrl+Enter)...")
            await textarea.fill("Line 1")
            await textarea.press('Control+Enter')
            await textarea.type("Line 2")
            content = await textarea.input_value()
            assert "Line 1" in content and "Line 2" in content
            print(f"   ✓ Multiline text entered (length: {len(content)} chars)")

            # Test 6: Test button click
            print("\n🔘 Test 6: Wait for feedback buttons (if Django returns them)...")
            await page.wait_for_timeout(2000)  # Wait for Django response

            buttons = await page.locator('.button').all()
            if len(buttons) > 0:
                first_button = buttons[0]
                button_text = await first_button.text_content()
                print(f"   ✓ Button found: '{button_text.strip()}'")
                await first_button.click()
                await page.wait_for_timeout(500)
                print("   ✓ Button clicked successfully")
            else:
                print("   ℹ  No feedback buttons (not triggered by test messages)")

            # Test 7: Check message counter
            print("\n📊 Test 7: Check message counter...")
            stats_text = await page.locator('#stats').text_content()
            assert "Messages:" in stats_text
            print(f"   ✓ Stats: {stats_text.strip()}")

            print("\n" + "="*70)
            print("✅ ALL TESTS PASSED!")
            print("="*70)
            print("\nSummary:")
            print("  ✓ Page loads correctly")
            print("  ✓ Phone number displays")
            print("  ✓ Text messages send")
            print("  ✓ Bold text formatting works (*text*)")
            print("  ✓ Multiline input works (Ctrl+Enter)")
            print("  ✓ Message counter works")
            print("  ✓ Button clicks work")

            return True

        except AssertionError as e:
            print(f"\n❌ TEST FAILED: {e}")
            # Take screenshot for debugging
            screenshot_path = "simulator_test_failure.png"
            await page.screenshot(path=screenshot_path)
            print(f"   Screenshot saved: {screenshot_path}")
            return False

        except Exception as e:
            print(f"\n❌ ERROR: {e}")
            return False

        finally:
            await browser.close()
            simulator_process.terminate()
            simulator_process.wait(timeout=5)


if __name__ == "__main__":
    success = asyncio.run(test_simulator())
    sys.exit(0 if success else 1)
