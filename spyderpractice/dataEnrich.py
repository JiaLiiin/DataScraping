from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from bs4 import BeautifulSoup
import time
import csv
import traceback
import os

BASE_URL = 'https://btbvn.vn'
CHROMEDRIVER_PATH = os.path.join(os.getcwd(), 'chromedriver-mac-x64', 'chromedriver')
INPUT_CSV_FILE = 'categorized_member_data_full_chrome.csv'
OUTPUT_JSON_FILE = 'full_member_data.json'
OUTPUT_CSV_FILE = 'full_member_data.csv'

def setup_driver():
    service = ChromeService(executable_path=CHROMEDRIVER_PATH)
    driver = webdriver.Chrome(service=service)
    return driver
    
def load_members_from_csv(filename):
    members_data = []
    with open(filename, 'r', newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            members_data.append(row)
    print(f"Successfully loaded {len(members_data)} members from {filename}.")
    return members_data

def scrape_member_detail_page(driver, detail_url):
    extra_data = {}
    try:
        print(detail_url)
        driver.get(detail_url)
        time.sleep(1.5)
        detail_soup = BeautifulSoup(driver.page_source, 'html.parser')    
        labels = detail_soup.find_all('label', class_='title-element-member')
        for label_tag in labels:
            label_text_raw = label_tag.get_text(strip=True)
            label_text = label_text_raw.replace(':', '').strip()
            content_div = label_tag.find_next_sibling('div', class_='content-element-member')
            if content_div:
                img_tag = label_tag.find('img')
                if img_tag:
                    link_tag = content_div.find('a', class_='hover-red')
                    link_url = link_tag['href'].strip() if link_tag and link_tag.get('href') else ''
                    if 'web.png' in img_tag.get('src', ''):
                        extra_data['網址'] = link_url
                    elif 'facebook.png' in img_tag.get('src', ''):
                        extra_data['Facebook'] = link_url
                    elif 'line.png' in img_tag.get('src', ''):
                        extra_data['Line'] = link_url
                    elif 'wechat.png' in img_tag.get('src', ''):
                        extra_data['WeChat'] = link_url
                else:
                    content_p = content_div.find('p')
                    content_text = content_p.get_text(strip=True) if content_p else content_div.get_text(strip=True)
                    if label_text == '電子郵件':
                        extra_data['E-mail'] = content_text
                    elif label_text == '公司電話':
                        extra_data['電話'] = content_text
                    elif label_text == '公司傳真':
                        extra_data['傳真'] = content_text
                    elif label_text == '公司名稱(中)':
                        extra_data['公司中文名稱'] = content_text
                    elif label_text == '公司名稱(越)':
                        extra_data['公司越南名稱'] = content_text
                    elif label_text == '公司名稱(英)':
                        extra_data['公司英文名稱'] = content_text
                    elif label_text == '所屬分區':
                        extra_data['分區'] = content_text
                    elif label_text == '公司負責人':
                        extra_data['負責人'] = content_text
                    elif label_text == '業務聯絡人':
                        extra_data['聯絡人'] = content_text
                    elif label_text == '聯絡電話':
                        extra_data['聯絡電話'] = content_text
                    elif label_text == '公司簡介':
                        extra_data['公司簡介'] = content_text
                    elif label_text == '更多信息':
                        extra_data['更多信息'] = content_text
                    elif label_text == '商業產品':
                        extra_data['商業產品'] = content_text
                    elif label_text == '公司地址(越)':
                        extra_data['公司地址(越)'] = content_text
                    elif label_text == '公司地址(中)':
                        extra_data['公司地址(中)'] = content_text
                    else:
                        extra_data[label_text] = content_text
                        
    except Exception:
        print(f"Error scraping {detail_url}")
        traceback.print_exc()
    return extra_data

def save_data_to_csv(data, filename):
    if not data:
        print("No data to save")
        return

    all_keys = set()
    for item in data:
        all_keys.update(item.keys())
    
    preferred_order = [
        '區域', '行業分類', '會員編號', '公司名稱', '詳情網址',
        '公司中文名稱', '公司英文名稱', '公司越南名稱',
        '聯絡人', '負責人', '業務聯絡人',
        '電話', '公司電話', '聯絡電話', '傳真', 'E-mail',
        '公司地址(中)', '公司地址(越)', '地址',
        '產業類別', '統一編號', '網址', 'Facebook', 'Line', 'WeChat',
        '公司簡介', '更多信息', '商業產品',
        '詳細頁面抓取錯誤', '錯誤'
    ]
    
    fieldnames = []
    for key in preferred_order:
        if key in all_keys:
            fieldnames.append(key)
    for key in sorted(list(all_keys - set(preferred_order))):
        fieldnames.append(key)
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)
        print(f"Data saved")
    except Exception as e:
        print(f"Error saving")

def enrich_members_from_csv():
    driver = setup_driver()
    if not driver:
        return []

    members_to_enrich = load_members_from_csv(INPUT_CSV_FILE)
    if not members_to_enrich:
        print("No data loaded from CSV")
        driver.quit()
        return []

    print(f"Editting csv")
    driver.maximize_window()
    time.sleep(1)

    for i, member_data in enumerate(members_to_enrich):
        print(f"Processing member {i+1}/{len(members_to_enrich)}: {member_data.get('會員編號', 'N/A')}")
        detail_url = member_data.get('詳情網址')
        if detail_url and detail_url != 'N/A':
            try:
                extra_data = scrape_member_detail_page(driver, detail_url)
                member_data.update(extra_data)
            except Exception as e:
                print(f"Failed: {member_data.get('會員編號', 'N/A')}: {e}")
                member_data['詳細頁面抓取錯誤'] = str(e)
            time.sleep(1.5)
        else:
            print(f"Skipping member {member_data.get('會員編號', 'N/A')}")
            member_data['詳細頁面抓取錯誤'] = "Missing or invalid detail URL"

    print("Data added")
    return members_to_enrich

if __name__ == "__main__":

    final_enriched_data = enrich_members_from_csv()
    if final_enriched_data:
        print(f"Data added: {len(final_enriched_data)}")
        save_data_to_csv(final_enriched_data, OUTPUT_CSV_FILE)
    else:
        print("No member data enriched")