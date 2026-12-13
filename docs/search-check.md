# День 13. Ревізія та перевірка пошуку, фільтрації та сортування

## 1. Поля для пошуку, фільтрації та сортування
Реалізовано у DatabaseManager.search_and_filter_spots(...) (database.py) та пункті меню 9 (ParkingService.search_filter_sort_spots() у services.py і main.py):
- Пошук (search_text): за текстовими полями spot_code та zone з використанням LIKE ? / LOWER(...) LIKE ? (у стандартному SQLite LOWER() перетворює на нижній регістр символи латиниці).
- Фільтрація:
  - за зоною (zone — частковий збіг);
  - за статусом (status — free, reserved, occupied, maintenance).
- Сортування (sort_by, descending): дозволені стовпці id, spot_code, zone, status, tariff_id у напрямках ASC (за зростанням) та DESC (за спаданням), з додатковим упорядкуванням s.id ASC.
- Відсутність збігів: виводиться повідомлення: Збігів за заданими умовами пошуку та фільтрації не знайдено.

## 2. Приклади SQL-запитів

Узагальнений запит:
SELECT s.id, s.spot_code, s.zone, s.tariff_id, s.status
FROM parking_spots s
WHERE 1=1
  -- опційно: AND (LOWER(s.spot_code) LIKE ? OR LOWER(s.zone) LIKE ?)
  -- опційно: AND LOWER(s.zone) LIKE ?
  -- опційно: AND s.status = ?
ORDER BY <allowed_column> <ASC|DESC>, s.id ASC;

Фільтрація за статусом occupied:
SELECT s.id, s.spot_code, s.zone, s.tariff_id, s.status
FROM parking_spots s
WHERE 1=1
  AND s.status = ?
ORDER BY s.id ASC, s.id ASC;

Пошук за текстом (наприклад, a-0) без урахування регістру:
SELECT s.id, s.spot_code, s.zone, s.tariff_id, s.status
FROM parking_spots s
WHERE 1=1
  AND (LOWER(s.spot_code) LIKE ? OR LOWER(s.zone) LIKE ?)
ORDER BY s.id ASC, s.id ASC;

## 3. Демонстраційні дані (8 об'єктів ParkingSpot)
У базі підготовлено 8 паркувальних місць у різних зонах і статусах:
- id=1, spot_code='A-01', zone='Зона А', tariff_id=1, status='free'
- id=2, spot_code='А-02', zone='Зона А', tariff_id=1, status='occupied'
- id=3, spot_code='А-03', zone='Зона А', tariff_id=1, status='reserved'
- id=4, spot_code='В-01', zone='Зона Б', tariff_id=1, status='maintenance'
- id=5, spot_code='В-02', zone='Зона Б', tariff_id=1, status='free'
- id=6, spot_code='С-01', zone='Зона В', tariff_id=1, status='free'
- id=7, spot_code='С-02', zone='Зона В', tariff_id=1, status='free'
- id=8, spot_code='D-01', zone='Зона Г', tariff_id=1, status='free'

## 4. Приклади запусків і результати

### Перевірка 1. Пошук без урахування регістру за кодом місця (a-0)
- Вхідні параметри: пошук — a-0, зона — порожньо, статус — усі, поле сортування — 1 (id), напрямок — 1 (ASC).
- Результат: повертає записи, чий spot_code або zone містить a-0 у нижньому регістрі (зокрема A-01).

### Перевірка 2. Фільтрація за статусом occupied
- Вхідні параметри: пошук — порожньо, зона — порожньо, статус — 3 (occupied), поле сортування — 1 (id), напрямок — 1 (ASC).
- Результат: Знайдено записів: 1 — ParkingSpot(id=2, code='А-02', zone='Зона А', tariff_id=1, status='occupied').

### Перевірка 3. Сортування за полем zone у напрямку DESC
- Вхідні параметри: пошук — порожньо, зона — порожньо, статус — усі, поле сортування — 3 (zone), напрямок — 2 (DESC).
- Результат: Знайдено записів: 8 — записи виведено у порядку від Зона Г до Зона А: D-01, С-01, С-02, В-01, В-02, A-01, А-02, А-03.

### Перевірка 4. Запит без збігів
- Вхідні параметри: пошук — неіснуючий_запит_xyz, зона — порожньо, статус — усі, сортування за замовчуванням (id, ASC).
- Результат: Збігів за заданими умовами пошуку та фільтрації не знайдено.