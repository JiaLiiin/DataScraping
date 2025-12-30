from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import time
import csv
import os

BASE_URL = 'https://btbvn.vn/member'
CHROMEDRIVER_PATH = os.path.join(os.getcwd(), 'chromedriver-mac-x64', 'chromedriver')
OUTPUT_JSON_FILE = 'categorized_member_data_full_chrome.json'
OUTPUT_CSV_FILE = 'categorized_member_data_full_chrome.csv'

def setup_driver():
    service = ChromeService(executable_path=CHROMEDRIVER_PATH)
    driver = webdriver.Chrome(service=service)
    return driver

def extract_dropdown(soup, select_id):
    options_data = []
    select_element = soup.find('select', id=select_id)
    if select_element:
        options = select_element.find_all('option')
        for option in options:
            value = option.get('value', '').strip()
            text = option.get_text(strip=True)
            if value or (options.index(option) == 0):
                options_data.append({'value': value, 'text': text})
    return options_data

def extract_member_info_from_page(soup, base_url):
    page_member_data = []
    results_container = soup.find('div', id='show_padding')
    if results_container:
        member_items = results_container.find_all('div', class_='member-item')
        if member_items:
            for item in member_items:
                member_code = 'N/A'
                company_name = 'N/A'
                full_url = ''
                member_code_tag = item.find('p', class_='maso-info')
                if member_code_tag:
                    member_code = member_code_tag.get_text(strip=True)

                company_link_element = item.find('h3', class_='member-info')
                if company_link_element:
                    company_link_tag = company_link_element.find('a')
                    if company_link_tag:
                        company_name = company_link_tag.get_text(strip=True)
                        relative_link = company_link_tag['href'] if 'href' in company_link_tag.attrs else ''
                        full_url = urljoin(base_url, relative_link)

                page_member_data.append({
                    '會員編號': member_code,
                    '公司名稱': company_name,
                    '詳情網址': full_url
                })
    return page_member_data

def save_data_to_csv(data, filename):
    if not data:
        print("No data to save")
        return
    fieldnames = ['區域', '行業分類', '會員編號', '公司名稱', '詳情網址', '錯誤']
    if data and isinstance(data[0], dict):
        all_keys = set()
        for item in data:
            all_keys.update(item.keys())
        fieldnames = sorted(list(all_keys), key=lambda x: ['區域', '行業分類', '會員編號', '公司名稱', '詳情網址', '錯誤'].index(x) if x in ['區域', '行業分類', '會員編號', '公司名稱', '詳情網址', '錯誤'] else len(['區域', '行業分類', '會員編號', '公司名稱', '詳情網址', '錯誤']))
    else:
        fieldnames = ['區域', '行業分類', '會員編號', '公司名稱', '詳情網址', '錯誤']

    with open(filename, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    print(f"Data saved")


def scrape_categorized_links():
    driver = setup_driver()
    all_categorized_data = []
    error_counter = 0

    try:
        driver.get(BASE_URL)
        driver.maximize_window()
        time.sleep(1)

        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.ID, "select-brand-list"))
            )
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.ID, "select-nghe-list"))
            )
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.ID, "show_padding"))
            )
            print("Page elements (dropdowns, results container) found")
        except TimeoutException:
            print("Page elements not found")
            driver.save_screenshot("timeout.png")
            return

        initial_soup = BeautifulSoup(driver.page_source, 'html.parser')
        area_options = extract_dropdown(initial_soup, 'select-brand-list')
        industry_options = extract_dropdown(initial_soup, 'select-nghe-list')

        if not area_options or not industry_options:
            driver.save_screenshot("dropdowns_not_found.png")
            return

        for area_index in range(len(area_options)):
            area_option = area_options[area_index]
            area_value = area_option['value']
            area_text = area_option['text']

            if area_index == 0 and (area_value == "" or "選擇區域" in area_text):
                print(f"Skipping default area option at index {area_index}: '{area_text}'")
                continue

            for industry_index in range(len(industry_options)):
                industry_option = industry_options[industry_index]
                industry_value = industry_option['value']
                industry_text = industry_option['text']

                if industry_index == 0 and (industry_value == "" or "行業分類" in industry_text):
                    print(f"Skipping default industry option at index {industry_index}: '{industry_text}' for area '{area_text}'")
                    continue

                print(f"\nSelecting Area: '{area_text}' (index {area_index}), Industry: '{industry_text}' (index {industry_index})")

                try:
                    area_select_elem = WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.ID, "select-brand-list"))
                    )
                    select_area = Select(area_select_elem)

                    industry_select_elem = WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.ID, "select-nghe-list"))
                    )
                    select_industry = Select(industry_select_elem)

                    old_results_html = driver.find_element(By.ID, "show_padding").get_attribute('innerHTML')

                    select_area.select_by_index(area_index)
                    select_industry.select_by_index(industry_index)

                    WebDriverWait(driver, 20).until(
                        lambda d: d.find_element(By.ID, "show_padding").get_attribute('innerHTML') != old_results_html
                    )

                    current_soup = BeautifulSoup(driver.page_source, 'html.parser')

                    current_page_members = extract_member_info_from_page(current_soup, BASE_URL)

                    if current_page_members:
                        for member_entry in current_page_members:
                            member_entry['區域'] = area_text
                            member_entry['行業分類'] = industry_text
                            all_categorized_data.append(member_entry)
                    else:
                        print("No member items found")

                except TimeoutException:
                    print(f"Timeout for'{area_text}', '{industry_text}' ")
                    driver.save_screenshot(f"timeout_error.png")
                    all_categorized_data.append({
                        '區域': area_text,
                        '行業分類': industry_text,
                        '會員編號': 'N/A',
                        '公司名稱': 'N/A',
                        '詳情網址': f"{BASE_URL}?area={area_value}&industry={industry_value}",
                        '錯誤': 'Timeout'
                    })
                except NoSuchElementException:
                    error_counter += 1
                    print(f"No such element for '{area_text}', '{industry_text}'")
                    driver.save_screenshot(f"no_element.png")
                    all_categorized_data.append({
                        '區域': area_text,
                        '行業分類': industry_text,
                        '會員編號': 'N/A',
                        '公司名稱': 'N/A',
                        '詳情網址': f"{BASE_URL}?area={area_value}&industry={industry_value}",
                        '錯誤': 'Element Not Found'
                    })
                except Exception as e:
                    error_counter += 1
                    print(f"Unexpected error '{area_text}', '{industry_text}'")
                    driver.save_screenshot(f"unexpected_error.png")
                    all_categorized_data.append({
                        '區域': area_text,
                        '行業分類': industry_text,
                        '會員編號': 'N/A',
                        '公司名稱': 'N/A',
                        '詳情網址': f"{BASE_URL}?area={area_value}&industry={industry_value}",
                        '錯誤': str(e)
                    })

                time.sleep(3)

    except Exception as e:
        print(f"Overarching error: {e}")
        driver.save_screenshot("overarching.png")
    finally:
        if driver:
            driver.quit()

    if all_categorized_data:
        print(f"\n--- Saving Collected Data ({len(all_categorized_data)} entries) ---")
        save_data_to_csv(all_categorized_data, OUTPUT_CSV_FILE)
    else:
        print("\nNo data was collected.")

if __name__ == "__main__":
    scrape_categorized_links()