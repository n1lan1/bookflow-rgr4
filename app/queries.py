"""SQL та зв'язок кожного питання з роллю, задачею і рішенням."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Report:
    title: str
    role: str
    task: str
    decision: str
    sql: str

REPORTS = {
'popular': Report('Які книги видавали найчастіше?', 'Керівник бібліотеки',
 'Оцінити попит на назви книг', 'Обрати назви для пріоритетного перегляду фонду', '''
SELECT b.id, b.title, COUNT(l.id) AS loans
FROM books b LEFT JOIN loans l ON l.book_id = b.id
GROUP BY b.id, b.title
ORDER BY loans DESC, b.id;'''),
'authors': Report('Які автори мають щонайменше п’ять видач?', 'Керівник бібліотеки',
 'Оцінити використання творів авторів', 'Визначити авторів для тематичної добірки', '''
SELECT a.id, a.name, COUNT(l.id) AS loans,
       COUNT(DISTINCT b.id) AS books
FROM authors a
JOIN book_authors ba ON ba.author_id = a.id
JOIN books b ON b.id = ba.book_id
JOIN loans l ON l.book_id = b.id
GROUP BY a.id, a.name
HAVING COUNT(l.id) >= 5
ORDER BY loans DESC, a.id;'''),
'overdue': Report('Які неповернені видачі прострочені?', 'Бібліотекар',
 'Перевірити строки користування', 'Скласти перелік звернень до навчальних читачів', '''
SELECT l.id, r.display_name, b.title, l.due_on,
       CAST(julianday(:as_of) - julianday(l.due_on) AS INTEGER)
       AS overdue_days
FROM loans l JOIN readers r ON r.id = l.reader_id
JOIN books b ON b.id = l.book_id
WHERE l.returned_on IS NULL AND l.due_on < :as_of
ORDER BY overdue_days DESC, l.id;'''),
'cohorts': Report('Які навчальні групи найактивніші?', 'Керівник бібліотеки',
 'Порівняти активність умовних груп', 'Визначити групи для додаткової комунікації', '''
SELECT r.cohort, COUNT(l.id) AS loans,
       COUNT(DISTINCT r.id) AS active_readers
FROM readers r JOIN loans l ON l.reader_id = r.id
JOIN books b ON b.id = l.book_id
GROUP BY r.cohort HAVING COUNT(l.id) >= 1
ORDER BY loans DESC, r.cohort;'''),
'monthly': Report('Як змінювалася кількість видач за місяцями?', 'Керівник бібліотеки',
 'Оцінити навантаження на обслуговування', 'Спланувати навчальний сценарій роботи персоналу', '''
SELECT substr(borrowed_on, 1, 7) AS month, COUNT(*) AS loans
FROM loans GROUP BY month ORDER BY month;'''),
'long_returns': Report('Які книги повертали найдовше?', 'Бібліотекар',
 'Оцінити середній строк завершених видач', 'Переглянути строк користування для обраних назв', '''
SELECT b.id, b.title,
       ROUND(AVG(julianday(l.returned_on) -
                 julianday(l.borrowed_on)), 2) AS avg_days,
       COUNT(*) AS returned_loans
FROM books b JOIN loans l ON l.book_id = b.id
WHERE l.returned_on IS NOT NULL
GROUP BY b.id, b.title HAVING COUNT(*) >= 2
ORDER BY avg_days DESC, b.id;'''),
'unused': Report('Які книги не мають жодної видачі?', 'Керівник бібліотеки',
 'Виявити невикористані назви', 'Обрати книги для популяризації у моделі', '''
SELECT b.id, b.title, b.download_count
FROM books b WHERE NOT EXISTS (
    SELECT 1 FROM loans l WHERE l.book_id = b.id
)
ORDER BY b.download_count DESC, b.id;'''),
'subjects': Report('Які тематики охоплюють кілька книг і мають попит?', 'Бібліотекар',
 'Зіставити тематики з активністю видач', 'Скласти тематичну добірку', '''
SELECT s.id, s.name, COUNT(DISTINCT b.id) AS books,
       COUNT(l.id) AS loans
FROM subjects s
JOIN book_subjects bs ON bs.subject_id = s.id
JOIN books b ON b.id = bs.book_id
LEFT JOIN loans l ON l.book_id = b.id
GROUP BY s.id, s.name
HAVING COUNT(DISTINCT b.id) >= 2
ORDER BY loans DESC, s.id;'''),
'above_average': Report('Хто користується фондом активніше за середнє?', 'Бібліотекар',
 'Виявити активних навчальних читачів', 'Обрати учасників навчальної програми рекомендацій', '''
SELECT r.id, r.display_name, COUNT(l.id) AS loans
FROM readers r LEFT JOIN loans l ON l.reader_id = r.id
GROUP BY r.id, r.display_name
HAVING COUNT(l.id) > (
    SELECT AVG(n) FROM (
        SELECT r2.id, COUNT(l2.id) AS n
        FROM readers r2 LEFT JOIN loans l2 ON l2.reader_id = r2.id
        GROUP BY r2.id
    )
)
ORDER BY loans DESC, r.id;'''),
'late_rate': Report('У яких груп найбільша частка пізніх повернень?', 'Керівник бібліотеки',
 'Порівняти дисципліну завершених видач', 'Визначити групи для пояснення правил користування', '''
SELECT r.cohort, COUNT(*) AS returned_loans,
       SUM(CASE WHEN l.returned_on > l.due_on THEN 1 ELSE 0 END)
       AS late_returns,
       ROUND(100.0 * SUM(CASE WHEN l.returned_on > l.due_on
                            THEN 1 ELSE 0 END) / COUNT(*), 2)
       AS late_percent
FROM readers r JOIN loans l ON l.reader_id = r.id
WHERE l.returned_on IS NOT NULL
GROUP BY r.cohort
ORDER BY late_percent DESC, r.cohort;''')
}

QUALITY = {
'duplicates': '''SELECT source_url, COUNT(*) AS duplicates
FROM books GROUP BY source_url HAVING COUNT(*) > 1;''',
'invalid_dates': '''SELECT id, borrowed_on, due_on, returned_on
FROM loans
WHERE due_on < borrowed_on
   OR (returned_on IS NOT NULL AND returned_on < borrowed_on);''',
'orphans': '''SELECT l.id FROM loans l
LEFT JOIN books b ON b.id = l.book_id
LEFT JOIN readers r ON r.id = l.reader_id
WHERE b.id IS NULL OR r.id IS NULL;'''
}
