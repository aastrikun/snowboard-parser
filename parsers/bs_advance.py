import requests
from bs4 import BeautifulSoup
import csv
import time
import re
import os

CSV = 'advance.csv'
BASE_URL = "https://shop.bs-advance.com/snowboard/snoubord/"
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
}
SLEEP_TIME = 1.5
MAX_ITEMS = 500

IMAGE_COUNTER = 1

def download_img(img_url, save_folder="images/bs_advance"):
    """Скачивает изображение и возвращает локальный путь."""
    global IMAGE_COUNTER
    try:
        if img_url.startswith('//'):
            img_url = 'https:' + img_url
        elif img_url.startswith('/'):
            img_url = 'https://shop.bs-advance.com' + img_url

        img_response = requests.get(img_url, stream=True, headers=HEADERS, timeout=10)
        if img_response.status_code == 200:
            os.makedirs(save_folder, exist_ok=True)
            img_name = os.path.join(save_folder, f"{IMAGE_COUNTER}.jpg")
            with open(img_name, 'wb') as f:
                for chunk in img_response.iter_content(1024):
                    f.write(chunk)
            print(f'[OK] Изображение {IMAGE_COUNTER} сохранено: {img_name}')
            IMAGE_COUNTER += 1
            return f"images/bs_advance/{IMAGE_COUNTER-1}.jpg"
        else:
            print(f'[!] Ошибка загрузки {img_url} (статус {img_response.status_code})')
    except Exception as e:
        print(f'[!] Ошибка скачивания {img_url}: {e}')
    return ""

def extract_price(price_text):
    """Извлекает число из строки с ценой."""
    if not price_text:
        return 0.0
    clean = re.sub(r'[^\d]', '', price_text)
    try:
        return float(clean) if clean else 0.0
    except ValueError:
        return 0.0

def parse_page(session, url):
    """Парсит одну страницу каталога и возвращает список товаров."""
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

    # Карточки товаров находятся в div с классом ty-grid-list__item
    items = soup.find_all('div', class_='ty-grid-list__item')

    if not items:
        print("Карточки товаров не найдены")
        return []

    print(f"Найдено карточек товаров: {len(items)}")

    for card in items:
        try:
            # --- Название и ссылка ---
            name_link = card.find('a', class_='product-title')
            if not name_link:
                continue
            name = name_link.text.strip()
            link = name_link.get('href', '')
            if link and not link.startswith('http'):
                link = 'https://shop.bs-advance.com' + link

            # --- Бренд (из названия, обычно первое слово) ---
            brand = name.split()[0] if name else ""
            # Модель — всё остальное
            model = name.replace(brand, '', 1).strip()

            # --- Изображение ---
            img_tag = card.find('img', class_='ty-pict')
            img_url = ""
            if img_tag and img_tag.get('src'):
                img_url = img_tag['src']
            elif img_tag and img_tag.get('data-src'):  # для lazy loading
                img_url = img_tag['data-src']
            image_local = download_img(img_url) if img_url else ""

            # --- Цены ---
            price_new = 0.0
            price_old = 0.0

            # Новая цена
            price_span = card.find('span', id=re.compile(r'sec_discounted_price_'))
            if price_span:
                price_new = extract_price(price_span.text)

            # Старая цена (если есть)
            old_price_span = card.find('span', class_='ty-list-price')
            if not old_price_span:
                old_price_span = card.find('span', class_='ty-strike')
            if old_price_span:
                price_old = extract_price(old_price_span.text)

            # Если старая цена не найдена, но есть скидка в тексте
            if price_old == 0 and 'Скидка' in card.text:
                # Пробуем найти цену зачёркнутую
                strike = card.find('span', style=re.compile(r'text-decoration:line-through'))
                if strike:
                    price_old = extract_price(strike.text)

            # --- Наличие (на сайте всегда "В наличии", но можно уточнить) ---
            availability = "В наличии"  # по умолчанию

            # --- Размеры (в этой карточке нет, оставим пустым) ---
            sizes = ""

            # Ключевой атрибут для дедупликации
            key_attr = f"{brand} {model}".strip()

            product = {
                'name': name,
                'brand': brand,
                'model': model,
                'price_old': price_old,
                'price_new': price_new,
                'availability': availability,
                'sizes': sizes,
                'category': 'Сноуборды',
                'url': link,
                'image_local': image_local,
                'key_attr': key_attr,
                'source': 'bs-advance.com'
            }
            products.append(product)

        except Exception as e:
            print(f"Ошибка при обработке карточки: {e}")
            continue

    return products

def get_next_page(soup):
    """Находит ссылку на следующую страницу."""
    # Ищем ссылку с текстом "Вперед"
    next_link = soup.find('a', class_='ty-pagination__next')
    if next_link and next_link.get('href'):
        return next_link['href']
    # Или по тексту
    next_span = soup.find('span', class_='ty-pagination__text', string='Вперед')
    if next_span:
        next_link = next_span.find_parent('a')
        if next_link and next_link.get('href'):
            return next_link['href']
    return None

def save_to_csv(products, filename):
    if not products:
        print("Нет данных для сохранения.")
        return
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter=',')
        writer.writerow(['name', 'brand', 'model', 'price_old', 'price_new', 'availability', 'sizes', 'category', 'url', 'image_local', 'key_attr', 'source'])
        for p in products:
            writer.writerow([
                p['name'],
                p['brand'],
                p['model'],
                p['price_old'],
                p['price_new'],
                p['availability'],
                p['sizes'],
                p['category'],
                p['url'],
                p['image_local'],
                p['key_attr'],
                p['source']
            ])
    print(f"Сохранено {len(products)} записей в {filename}")

def test_one_page():
    """Тестирует парсинг одной страницы."""
    session = requests.Session()
    session.headers.update(HEADERS)
    products = parse_page(session, BASE_URL)
    print(f"\nНайдено товаров на первой странице: {len(products)}")
    if products:
        print("\nПример первых трёх товаров:")
        for i, p in enumerate(products[:3]):
            print(f"{i+1}. {p['name']} | {p['brand']} {p['model']} | Цена: {p['price_new']} (старая: {p['price_old']})")

def main():
    """Основная функция с пагинацией и защитой от повторов."""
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

        # Получаем HTML для поиска следующей страницы
        try:
            r = session.get(url)
            soup = BeautifulSoup(r.text, 'lxml')
            next_path = get_next_page(soup)
            if next_path:
                if next_path.startswith('/'):
                    next_url = 'https://shop.bs-advance.com' + next_path
                elif next_path.startswith('?'):
                    base = BASE_URL.split('?')[0]
                    next_url = base + next_path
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