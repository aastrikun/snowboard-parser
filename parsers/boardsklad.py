import requests
from bs4 import BeautifulSoup
import csv
import time
import re
import os

CSV = 'boardsklad.csv'
BASE_URL = "https://www.boardsklad.ru/snowboards-cat/?alltovar=1"
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}
SLEEP_TIME = 1.5
MAX_ITEMS = 500

IMAGE_COUNTER = 1

def download_img(img_url, save_folder="images/boardsklad"):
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
            return f"images/boardsklad/{IMAGE_COUNTER-1}.jpg"
        else:
            print(f'[!] Ошибка загрузки {img_url} (статус {img_response.status_code})')
    except Exception as e:
        print(f'[!] Ошибка скачивания {img_url}: {e}')
    return ""

def extract_price(price_text):
    """Извлекает число из строки с ценой (отсекает проценты и лишнее)."""
    if not price_text:
        return 0.0
    # Убираем процентные значения (например, "-50%") и оставляем только цифры
    clean = re.sub(r'[^\d]', '', price_text.split('%')[-1])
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
    items = soup.find_all('div', class_='new-catalog-item')

    if not items:
        print("Карточки товаров (class='new-catalog-item') не найдены")
        return []

    print(f"Найдено карточек товаров: {len(items)}")

    for card in items:
        try:
            # --- Название ---
            name_tag = card.find('a', itemprop='url')
            name = name_tag.text.strip() if name_tag else ""

            # --- Бренд и модель ---
            brand_meta = card.find('meta', itemprop='brand')
            brand = brand_meta['content'] if brand_meta and brand_meta.get('content') else ""

            model_meta = card.find('meta', itemprop='model')
            model = model_meta['content'] if model_meta and model_meta.get('content') else ""

            # --- Цены ---
            price_old = 0.0
            price_new = 0.0
            price_block = card.find('div', itemprop='offers')
            if price_block:
                # Новая цена
                new_price_span = price_block.find('div', class_='new')
                if new_price_span:
                    price_new = extract_price(new_price_span.text)
                # Старая цена
                old_price_span = price_block.find('div', class_='old')
                if old_price_span:
                    old_text = old_price_span.text
                    match = re.search(r'(\d+)', old_text)
                    if match:
                        price_old = float(match.group(1))

            # --- Ссылка ---
            link = ""
            if name_tag and name_tag.get('href'):
                link = name_tag['href']
                if not link.startswith('http'):
                    link = 'https://www.boardsklad.ru' + link

            # --- Изображение ---
            img_tag = card.find('img', itemprop='image')
            img_url = ""
            if img_tag and img_tag.get('src'):
                img_url = img_tag['src']
                if img_url.startswith('//'):
                    img_url = 'https:' + img_url
                elif not img_url.startswith('http'):
                    img_url = 'https://www.boardsklad.ru' + img_url
            image_local = download_img(img_url) if img_url else ""

            # --- Характеристики и наличие ---
            desc_block = card.find('div', class_='new-catalog-item-desc')
            purpose = stiffness = level = width = ""
            availability = "Нет в наличии"

            if desc_block:
                # Проверяем наличие текста "В наличии" внутри блока описания
                if 'В наличии' in desc_block.get_text():
                    availability = "В наличии"

                # Извлекаем характеристики по строкам
                lines = desc_block.get_text().split('\n')
                for line in lines:
                    if 'Назначение:' in line:
                        purpose = line.replace('Назначение:', '').strip()
                    elif 'Жесткость:' in line:
                        stiffness = line.replace('Жесткость:', '').strip()
                    elif 'Уровень катания:' in line:
                        level = line.replace('Уровень катания:', '').strip()
                    elif 'Ширина:' in line:
                        width = line.replace('Ширина:', '').strip()

            key_attr = f"{brand} {model}".strip()

            product = {
                'name': name,
                'brand': brand,
                'model': model,
                'price_old': price_old,
                'price_new': price_new,
                'availability': availability,
                'purpose': purpose,
                'stiffness': stiffness,
                'level': level,
                'width': width,
                'url': link,
                'image_local': image_local,
                'key_attr': key_attr,
                'source': 'boardsklad.ru'
            }
            products.append(product)

        except Exception as e:
            print(f"Ошибка при обработке карточки: {e}")
            continue

    return products

def get_next_page(soup):
    """Находит ссылку на следующую страницу."""
    next_link = soup.find('a', string=re.compile(r'следующая', re.IGNORECASE))
    if next_link and next_link.get('href'):
        return next_link['href']
    return None

def save_to_csv(products, filename):
    if not products:
        print("Нет данных для сохранения.")
        return
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter=',')
        writer.writerow(['name', 'brand', 'model', 'price_old', 'price_new', 'availability', 'purpose', 'stiffness', 'level', 'width', 'url', 'image_local', 'key_attr', 'source'])
        for p in products:
            writer.writerow([
                p['name'],
                p['brand'],
                p['model'],
                p['price_old'],
                p['price_new'],
                p['availability'],
                p['purpose'],
                p['stiffness'],
                p['level'],
                p['width'],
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
            print(f"{i+1}. {p['name']} | {p['brand']} {p['model']} | Цена: {p['price_new']} (старая: {p['price_old']}) | {p['availability']}")

def main():
    global IMAGE_COUNTER
    session = requests.Session()
    session.headers.update(HEADERS)
    all_products = []
    url = BASE_URL
    page_num = 1
    visited_urls = set()

    while url and url not in visited_urls:
        visited_urls.add(url)
        print(f"\n--- Страница {page_num} ---")
        products = parse_page(session, url)
        all_products.extend(products)
        print(f"Собрано товаров на странице: {len(products)}. Всего: {len(all_products)}")

        if len(all_products) >= MAX_ITEMS:
            print(f"Достигнуто необходимое количество товаров ({MAX_ITEMS}). Останавливаем сбор.")
            break

        try:
            r = session.get(url)
            soup = BeautifulSoup(r.text, 'lxml')
            next_path = get_next_page(soup)
            if next_path:
                if next_path.startswith('?'):
                    base = BASE_URL.split('?')[0]
                    next_url = base + next_path
                elif not next_path.startswith('http'):
                    next_url = 'https://www.boardsklad.ru' + next_path
                else:
                    next_url = next_path

                if next_url == url or next_url in visited_urls:
                    print("Обнаружено зацикливание. Останавливаем.")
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
    #test_one_page()
    main()