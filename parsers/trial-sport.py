import requests
from bs4 import BeautifulSoup
import csv
import time
import re
import os

CSV = 'trial_sport.csv'
BASE_URL = "https://trial-sport.ru/gds.php?s=51526&c1=1070639&c2=1078224"
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}
SLEEP_TIME = 1.5
MAX_ITEMS = 500

IMAGE_COUNTER = 1

def download_img(img_url, save_folder="images/trial"):
    global IMAGE_COUNTER
    try:
        img_response = requests.get(img_url, stream=True, headers=HEADERS, timeout=10)
        if img_response.status_code == 200:
            os.makedirs(save_folder, exist_ok=True)
            img_name = os.path.join(save_folder, f"{IMAGE_COUNTER}.jpg")
            with open(img_name, 'wb') as f:
                for chunk in img_response.iter_content(1024):
                    f.write(chunk)
            print(f'[OK] Изображение {IMAGE_COUNTER} сохранено: {img_name}')
            IMAGE_COUNTER += 1
            return f"images/trial/{IMAGE_COUNTER-1}.jpg"
        else:
            print(f'[!] Ошибка загрузки {img_url} (статус {img_response.status_code})')
    except Exception as e:
        print(f'[!] Ошибка скачивания {img_url}: {e}')
    return ""

def extract_price(price_text):
    if not price_text:
        return 0.0
    clean = re.sub(r'[^\d,]', '', price_text.replace(' ', '').replace(' ', ''))
    clean = clean.replace(',', '.')
    try:
        return float(clean) if clean else 0.0
    except ValueError:
        return 0.0

def parse_page(session, url):
    print(f"Парсинг страницы: {url}")
    try:
        r = session.get(url)
        if r.status_code != 200:
            print(f"Ошибка загрузки: {r.status_code}")
            return []
    except Exception as e:
        print(f"Ошибка запроса: {e}")
        return []

    soup = BeautifulSoup(r.text, 'lxml')
    products = []
    items = soup.find_all('div', class_='object ga')

    if not items:
        print("Карточки товаров (class='object ga') не найдены")
        return []

    print(f"Найдено карточек товаров: {len(items)}")

    for card in items:
        try:
            # --- Название ---
            name_tag = card.find('a', class_='title')
            if not name_tag:
                continue
            name_span = name_tag.find('span')
            name = name_span.text.strip() if name_span else name_tag.text.strip()
            if not name:
                continue

            # --- Бренд ---
            brand_tag = card.find('span', class_='brand')
            brand = brand_tag.find('span', class_='blue').text.strip() if brand_tag and brand_tag.find('span', class_='blue') else ""

            # --- Сезон ---
            season_tag = card.find('span', class_='collection')
            season = season_tag.find('span', class_='value').text.strip() if season_tag and season_tag.find('span', class_='value') else ""

            # --- Цены ---
            price_old = 0.0
            price_new = 0.0
            old_price_tag = card.find('span', class_='price')
            if old_price_tag:
                old_value = old_price_tag.find('span', class_='value')
                if old_value:
                    price_old = extract_price(old_value.text)
            new_price_tag = card.find('span', class_='discount')
            if new_price_tag:
                new_value = new_price_tag.find('span', class_='value')
                if new_value:
                    price_new = extract_price(new_value.text)
            if price_new == 0 and price_old > 0:
                price_new = price_old
                price_old = 0.0

            # --- Наличие ---
            availability = 0
            avail_tag = card.find('span', class_='available')
            if avail_tag:
                avail_link = avail_tag.find('a')
                if avail_link:
                    match = re.search(r'(\d+)', avail_link.text)
                    if match:
                        availability = int(match.group(1))

            # --- Ссылка ---
            link = ""
            if name_tag and name_tag.get('href'):
                link = name_tag['href']
                if not link.startswith('http'):
                    link = 'https://trial-sport.ru' + link

            # --- Изображение ---
            img_tag = card.find('div', class_='img').find('img') if card.find('div', class_='img') else None
            img_url = ""
            if img_tag and img_tag.get('src'):
                img_url = img_tag['src']
                if img_url.startswith('//'):
                    img_url = 'https:' + img_url
                elif not img_url.startswith('http'):
                    img_url = 'https://trial-sport.ru' + img_url
            image_local = download_img(img_url) if img_url else ""

            # Модель
            model = name.replace(brand, '').replace('Сноуборд', '').strip()
            key_attr = f"{brand} {model} {season}".strip()

            product = {
                'name': name,
                'brand': brand,
                'model': model,
                'season': season,
                'price_old': price_old,
                'price_new': price_new,
                'availability': availability,
                'url': link,
                'image_local': image_local,
                'key_attr': key_attr,
                'source': 'trial-sport.ru'
            }
            products.append(product)

        except Exception as e:
            print(f"Ошибка при обработке карточки: {e}")
            continue

    return products

def get_next_page(soup):
    """Находит ссылку на следующую страницу по параметру pg=."""
    pagination_links = soup.find_all('a', href=re.compile(r'pg=\d+'))
    if not pagination_links:
        return None

    current_page = None
    current_span = soup.find('span', class_='current')
    if current_span:
        try:
            current_page = int(current_span.text.strip())
        except:
            pass

    if not current_page:
        pages = []
        for link in pagination_links:
            match = re.search(r'pg=(\d+)', link['href'])
            if match:
                pages.append(int(match.group(1)))
        if pages:
            current_page = max(pages) - 1
        else:
            return None

    for link in pagination_links:
        match = re.search(r'pg=(\d+)', link['href'])
        if match and int(match.group(1)) == current_page + 1:
            return link['href']

    return None

def save_to_csv(products, filename):
    if not products:
        print("Нет данных для сохранения.")
        return
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter=',')
        writer.writerow(['name', 'brand', 'model', 'season', 'price_old', 'price_new', 'availability', 'url', 'image_local', 'key_attr', 'source'])
        for p in products:
            writer.writerow([
                p['name'],
                p['brand'],
                p['model'],
                p['season'],
                p['price_old'],
                p['price_new'],
                p['availability'],
                p['url'],
                p['image_local'],
                p['key_attr'],
                p['source']
            ])
    print(f"Сохранено {len(products)} записей в {filename}")

def test_one_page():
    session = requests.Session()
    session.headers.update(HEADERS)
    products = parse_page(session, BASE_URL)
    print(f"\nНайдено товаров на первой странице: {len(products)}")
    if products:
        print("\nПример первых трёх товаров:")
        for i, p in enumerate(products[:3]):
            print(f"{i+1}. {p['name']} | Бренд: {p['brand']} | Модель: {p['model']} | Сезон: {p['season']} | Цена новая: {p['price_new']} | Старая: {p['price_old']} | Магазинов: {p['availability']} | Изображение: {p['image_local']}")

def main():
    global IMAGE_COUNTER
    session = requests.Session()
    session.headers.update(HEADERS)
    all_products = []
    url = BASE_URL
    page_num = 1
    visited_urls = set()  # множество уже обработанных URL

    while url and url not in visited_urls:
        visited_urls.add(url)
        print(f"\n--- Страница {page_num} ---")
        products = parse_page(session, url)
        all_products.extend(products)
        print(f"Собрано товаров на странице: {len(products)}. Всего: {len(all_products)}")

        if len(all_products) >= MAX_ITEMS:
            print(f"Достигнуто необходимое количество товаров ({MAX_ITEMS}). Останавливаем сбор.")
            break

        # Получаем HTML текущей страницы для поиска следующей
        try:
            r = session.get(url)
            soup = BeautifulSoup(r.text, 'lxml')
            next_path = get_next_page(soup)
            if next_path:
                if next_path.startswith('?'):
                    base = BASE_URL.split('?')[0]
                    next_url = base + next_path
                elif not next_path.startswith('http'):
                    next_url = 'https://trial-sport.ru' + next_path
                else:
                    next_url = next_path

                # Проверка на зацикливание (если следующий URL совпадает с текущим или уже посещён)
                if next_url == url or next_url in visited_urls:
                    print("Обнаружено зацикливание или повтор страницы. Останавливаем.")
                    break
                url = next_url
                page_num += 1
                time.sleep(SLEEP_TIME)
            else:
                url = None
        except Exception as e:
            print(f"Ошибка при переходе на следующую страницу: {e}")
            break

    save_to_csv(all_products, CSV)

if __name__ == "__main__":
    # test_one_page()
    main()