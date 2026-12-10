create table users (
  id int auto_increment primary key,
  email varchar(255) not null,
  password_hash varchar(255) not null,
  display_name varchar(100) not null,
  role enum('user', 'admin') not null default 'user',
  created_at datetime not null default current_timestamp,
  unique key unique_email (email)
);

insert into users (email, password_hash, display_name, role)
values ('admin@gmail.com', '$2b$12$tn9ZhH6ZOiSzWH3Q1tHIg.UWzAyg6P4XY8aF5GjknLcNJQRRv5Ok6', 'admin', 'admin');

create table books (
    id int auto_increment primary key,
    open_library_key varchar(64) not null,
    title varchar(500) not null,
    authors json not null,
    subjects json not null,
    description text,
    cover_url varchar(500) not null,
    first_publish_year smallint,
    raw_json json,
    cached_at datetime not null default current_timestamp,
    unique key unique_open_library_key (open_library_key)
);

create table book_shelves (
    id int auto_increment primary key,
    book_id int not null,
    shelf varchar(64) not null,
    position int not null,
    unique key unique_shelf_book (shelf, book_id),
    key shelf_order (shelf, position),
    constraint fk_shelf_book foreign key (book_id) references books (id) on delete cascade
);

create table library_entries (
    id int auto_increment primary key,
    user_id int not null,
    book_id int not null,
    status enum('want_to_read', 'reading', 'finished') not null default 'want_to_read',
    started_at date,
    finished_year smallint,
    finished_month tinyint,
    finished_day tinyint,
    updated_at datetime not null default current_timestamp on update current_timestamp,
    unique key unique_user_book (user_id, book_id),
    constraint fk_library_user foreign key (user_id) references users (id) on delete cascade,
    constraint fk_library_book foreign key (book_id) references books (id) on delete cascade
);

create table goals (
    id int auto_increment primary key,
    user_id int not null,
    year smallint not null,
    target_books int not null,
    unique key unique_user_year (user_id, year),
    constraint fk_goal_user foreign key (user_id) references users (id) on delete cascade
);

create table reviews (
    id int auto_increment primary key,
    user_id int not null,
    book_id int not null,
    rating decimal(3,2) not null,
    body text,
    created_at datetime not null default current_timestamp,
    unique key unique_user_review (user_id, book_id),
    constraint fk_review_user foreign key (user_id) references users (id) on delete cascade,
    constraint fk_review_book foreign key (book_id) references books (id) on delete cascade,
    constraint chk_rating check (
        rating between 0 and 5
        and mod(rating * 4, 1) = 0
    )
);

create table endpoint_usage (
    id int auto_increment primary key,
    method varchar(8) not null,
    path varchar(255) not null,
    status_code smallint not null,
    latency_ms int not null,
    user_id int,
    called_at datetime not null default current_timestamp,
    key usage_by_endpoint (method, path),
    constraint fk_usage_user foreign key (user_id) references users (id) on delete set null
);
