import pandas as pd
import mysql.connector
from mysql.connector import Error
import numpy as np

CSV_FILE = 'snowboards_merged.csv'  
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '12345',
    'database': 'snowboard_shop'
}

def clean_value(val):
    """Заменяет NaN на None, остальное оставляет как есть."""
    if pd.isna(val):
        return None
    return val

def load_data():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("✅ Подключение к БД успешно")

        df = pd.read_csv(CSV_FILE)
        print(f"📄 Загружено {len(df)} записей из CSV")

        unique_products = df.drop_duplicates(subset='key_attr')[['brand', 'model', 'name', 'category', 'key_attr']]

        product_map = {}
        for _, row in unique_products.iterrows():
            sql = """
                INSERT INTO products (brand, model, name, category, key_attr)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                clean_value(row['brand']),
                clean_value(row['model']),
                clean_value(row['name']),
                clean_value(row['category']),
                clean_value(row['key_attr'])
            ))
            product_id = cursor.lastrowid
            product_map[row['key_attr']] = product_id
        conn.commit()
        print(f"✅ Вставлено {len(unique_products)} товаров в products")

        offers_inserted = 0
        for _, row in df.iterrows():
            product_id = product_map.get(row['key_attr'])
            if product_id is None:
                print(f"⚠️ Пропущен товар с key_attr={row['key_attr']} (не найден в products)")
                continue

            sql = """
                INSERT INTO offers (
                    product_id, source, price_new, price_old,
                    availability, sizes, url, image_local
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                product_id,
                clean_value(row['source']),
                clean_value(row['price_new']),
                clean_value(row['price_old']),
                clean_value(row['availability']),
                clean_value(row['sizes']),
                clean_value(row['url']),
                clean_value(row['image_local'])
            ))
            offers_inserted += 1
        conn.commit()
        print(f"✅ Вставлено {offers_inserted} предложений в offers")

    except Error as e:
        print(f"❌ Ошибка MySQL: {e}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()
            print("🔌 Соединение закрыто")

if __name__ == "__main__":
    load_data()