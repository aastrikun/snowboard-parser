CREATE DATABASE IF NOT EXISTS snowboard_shop
CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE snowboard_shop;

CREATE TABLE IF NOT EXISTS products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    brand VARCHAR(100) NOT NULL,
    model VARCHAR(255) NOT NULL,
    name VARCHAR(500) NOT NULL,
    category VARCHAR(100) DEFAULT 'Сноуборды',
    key_attr VARCHAR(500) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS offers (
    offer_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    source VARCHAR(50) NOT NULL,
    price_new DECIMAL(10,2),
    price_old DECIMAL(10,2) DEFAULT 0.00,
    availability VARCHAR(50),
    sizes TEXT,
    url VARCHAR(1000),
    image_local VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    INDEX idx_source (source),
    INDEX idx_price (price_new)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;