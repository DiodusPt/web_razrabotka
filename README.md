
# Предметное описание проекта
## Веб-платформа онлайн-курсов

### 1. Цель проекта

Разработка веб-платформы для размещения, изучения и управления онлайн-курсами.

### 2. Основные функции

- Регистрация и авторизация пользователей.
- Просмотр курсов и категорий.
- Запись на курсы и изучение уроков.
- Отслеживание прогресса обучения.
- Создание и редактирование курсов преподавателями.
- Управление пользователями и курсами администратором.

### 3. Роли пользователей

1. **Студент** — записывается на курсы и изучает материалы.
2. **Преподаватель** — создаёт курсы и добавляет уроки.
3. **Администратор** — управляет пользователями и содержимым платформы.

### 4. Используемые технологии

- Python и Flask — серверная часть.
- SQLite — база данных.
- HTML и CSS — оформление страниц.
- Jinja2 — шаблоны веб-страниц.

### 5. Структура базы данных

База данных состоит из пяти основных таблиц:

- `users` — пользователи.
- `categories` — категории курсов.
- `courses` — курсы.
- `lessons` — уроки.
- `enrollments` — записи студентов на курсы.

### 6. ER-диаграмма базы данных

```mermaid
erDiagram
    USERS {
        INTEGER id PK
        VARCHAR username
        VARCHAR email
        VARCHAR password
        VARCHAR role
        DATETIME created_at
    }

    CATEGORIES {
        INTEGER id PK
        VARCHAR name
        TEXT description
    }

    COURSES {
        INTEGER id PK
        VARCHAR title
        TEXT description
        INTEGER category_id FK
        INTEGER teacher_id FK
        DATETIME created_at
    }

    LESSONS {
        INTEGER id PK
        INTEGER course_id FK
        VARCHAR title
        TEXT content
        INTEGER lesson_order
    }

    ENROLLMENTS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER course_id FK
        VARCHAR status
        DATETIME enrolled_at
    }

    USERS ||--o{ COURSES : creates
    CATEGORIES ||--o{ COURSES : contains
    COURSES ||--o{ LESSONS : includes
    USERS ||--o{ ENROLLMENTS : enrolls
    COURSES ||--o{ ENROLLMENTS : has
```

### 7. Ожидаемый результат

Работающая веб-платформа, позволяющая студентам проходить онлайн-курсы, преподавателям размещать учебные материалы, а администраторам управлять системой.
