# Веб-платформа онлайн-курсов
Проект представляет собой веб-платформу для создания, размещения и прохождения онлайн-курсов. Платформа поддерживает три основные роли пользователей: студент, преподаватель и администратор.
### 1. Реализованные возможности
- Регистрация и авторизация пользователей.
- Разделение пользователей по ролям.
- Просмотр списка курсов и их категорий.
- Запись студентов на курсы.
- Просмотр уроков и учебных материалов.
- Отслеживание прогресса обучения.
- Создание и редактирование курсов преподавателями.
- Добавление и управление уроками.
- Оставление отзывов и оценок курсам.
- Прохождение тестов и сохранение результатов.\
- Выдача сертификатов после завершения обучения.
- Администрирование пользователей и курсов.

### 2. Роли пользователей

1. **Студент** — записывается на курсы, изучает уроки, проходит тесты, отслеживает прогресс и получает сертификаты.
2. **Преподаватель** — создаёт курсы, добавляет уроки и учебные материалы, управляет содержанием своих курсов.
3. **Администратор** — управляет пользователями и контролирует содержимое платформы.

### 3. Используемые технологии

- Python и Flask — серверная часть.
- SQLite — база данных.
- HTML и CSS — оформление страниц.
- Jinja2 — шаблоны веб-страниц.

### 4. Структура базы данных

База данных состоит из 10 таблиц:

- `users` - хранение данных пользователей и их ролей.
- `categories` - категории курсов.
- `courses` - информация об онлайн-курсах.
- `lessons` - уроки курсов.
- `enrollments` - записи студентов на курсы.
- `lesson_progress` - прогресс прохождения уроков.
- `reviews` - отзывы и оценки курсов.
- `certificates` - сертификаты об окончании курсов.
- `quizzes` - тесты к урокам.
- `quiz_results` - результаты прохождения тестов.

### 6. ER-диаграмма базы данных

```mermaid
erDiagram
    USERS {
        INTEGER id PK
        TEXT username
        TEXT email
        TEXT password
        TEXT role
        DATETIME created_at
    }

    CATEGORIES {
        INTEGER id PK
        TEXT name
        TEXT description
    }

    COURSES {
        INTEGER id PK
        TEXT title
        TEXT description
        INTEGER category_id FK
        INTEGER teacher_id FK
        DATETIME created_at
    }

    LESSONS {
        INTEGER id PK
        INTEGER course_id FK
        TEXT title
        TEXT content
        INTEGER lesson_order
    }

    ENROLLMENTS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER course_id FK
        TEXT status
        DATETIME enrolled_at
    }

    LESSON_PROGRESS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER lesson_id FK
        INTEGER is_completed
        DATETIME completed_at
    }

    REVIEWS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER course_id FK
        INTEGER rating
        TEXT comment
        DATETIME created_at
    }

    CERTIFICATES {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER course_id FK
        TEXT certificate_number
        DATETIME issued_at
    }

    QUIZZES {
        INTEGER id PK
        INTEGER lesson_id FK
        TEXT title
        TEXT description
    }

    QUIZ_RESULTS {
        INTEGER id PK
        INTEGER quiz_id FK
        INTEGER user_id FK
        INTEGER score
        DATETIME completed_at
    }

    USERS ||--o{ COURSES : creates
    CATEGORIES ||--o{ COURSES : contains
    COURSES ||--o{ LESSONS : includes
    USERS ||--o{ ENROLLMENTS : enrolls
    COURSES ||--o{ ENROLLMENTS : has
    USERS ||--o{ LESSON_PROGRESS : tracks
    LESSONS ||--o{ LESSON_PROGRESS : tracks
    USERS ||--o{ REVIEWS : writes
    COURSES ||--o{ REVIEWS : receives
    USERS ||--o{ CERTIFICATES : receives
    COURSES ||--o{ CERTIFICATES : awards
    LESSONS ||--o{ QUIZZES : contains
    QUIZZES ||--o{ QUIZ_RESULTS : has
    USERS ||--o{ QUIZ_RESULTS : completes
```

### 7. Ожидаемый результат

Работающая веб-платформа, позволяющая студентам проходить онлайн-курсы, преподавателям размещать учебные материалы, а администраторам управлять системой.
