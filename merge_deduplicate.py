import pandas as pd
import os

base_dir = r'C:\Users\Strikun\Downloads\курсовая'

files = [
    os.path.join(base_dir, 'trial_sport.csv'),
    os.path.join(base_dir, 'boardsklad.csv'),
    os.path.join(base_dir, 'bs_advance.csv')
]

priority = {
    'trial-sport.ru': 1,
    'boardsklad.ru': 2,
    'bs-advance.com': 3
}

df_list = []
for file in files:
    if os.path.exists(file):
        df = pd.read_csv(file)
        print(f"Файл {file}: {len(df)} записей")
        df_list.append(df)
    else:
        print(f"Файл {file} не найден, пропускаем.")

if not df_list:
    print("Нет данных для обработки.")
    exit()

df_all = pd.concat(df_list, ignore_index=True)
print(f"\nВсего записей до дедупликации: {len(df_all)}")


df_all['clean_key'] = df_all['key_attr'].str.lower().str.strip()

df_all['priority'] = df_all['source'].map(priority).fillna(4)

df_all_sorted = df_all.sort_values(['clean_key', 'priority'])

df_unique = df_all_sorted.drop_duplicates(subset='clean_key', keep='first')

print(f"Записей после дедупликации: {len(df_unique)}")

output_path = os.path.join(base_dir, 'snowboards_merged.csv')
df_unique.to_csv(output_path, index=False, encoding='utf-8-sig')
print(f"\n✅ Результат сохранён в: {output_path}")

print("\nСтатистика по источникам:")
print(df_unique['source'].value_counts())