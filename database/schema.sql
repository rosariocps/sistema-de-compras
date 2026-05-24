
-- Sistema de Compras - Schema de Base de Datos

CREATE DATABASE IF NOT EXISTS sistema_compras
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE sistema_compras;

CREATE TABLE IF NOT EXISTS proveedores (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL,
    ruc         VARCHAR(11)  NOT NULL UNIQUE,
    direccion   VARCHAR(200),
    telefono    VARCHAR(20),
    email       VARCHAR(100),
    estado      TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '1=activo, 0=inactivo',
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_nombre (nombre),
    INDEX idx_estado (estado)
);


CREATE TABLE IF NOT EXISTS productos (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    codigo        VARCHAR(20)    NOT NULL UNIQUE,
    nombre        VARCHAR(100)   NOT NULL,
    descripcion   TEXT,
    precio_compra DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    stock         INT            NOT NULL DEFAULT 0,
    categoria     VARCHAR(50),
    proveedor_id  INT,
    estado        TINYINT(1)     NOT NULL DEFAULT 1 COMMENT '1=activo, 0=inactivo',
    created_at    TIMESTAMP      DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_producto_proveedor
        FOREIGN KEY (proveedor_id) REFERENCES proveedores(id) ON DELETE SET NULL,
    INDEX idx_codigo (codigo),
    INDEX idx_nombre (nombre),
    INDEX idx_categoria (categoria)
);


CREATE TABLE IF NOT EXISTS ordenes_compra (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    numero_orden  VARCHAR(20)    NOT NULL UNIQUE,
    fecha         DATE           NOT NULL,
    proveedor_id  INT            NOT NULL,
    estado        ENUM('pendiente','aprobado','recibido','cancelado')
                                 NOT NULL DEFAULT 'pendiente',
    total         DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    observaciones TEXT,
    created_at    TIMESTAMP      DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_orden_proveedor
        FOREIGN KEY (proveedor_id) REFERENCES proveedores(id),
    INDEX idx_numero_orden (numero_orden),
    INDEX idx_estado (estado),
    INDEX idx_fecha (fecha)
);


CREATE TABLE IF NOT EXISTS detalle_orden (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    orden_id         INT           NOT NULL,
    producto_id      INT           NOT NULL,
    cantidad         INT           NOT NULL,
    precio_unitario  DECIMAL(10,2) NOT NULL,
    subtotal         DECIMAL(10,2) NOT NULL,
    CONSTRAINT fk_detalle_orden
        FOREIGN KEY (orden_id) REFERENCES ordenes_compra(id) ON DELETE CASCADE,
    CONSTRAINT fk_detalle_producto
        FOREIGN KEY (producto_id) REFERENCES productos(id),
    INDEX idx_orden_id (orden_id)
);


CREATE TABLE IF NOT EXISTS recepciones (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    orden_id         INT          NOT NULL UNIQUE,
    fecha_recepcion  DATE         NOT NULL,
    observaciones    TEXT,
    usuario          VARCHAR(50)  NOT NULL DEFAULT 'admin',
    created_at       TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_recepcion_orden
        FOREIGN KEY (orden_id) REFERENCES ordenes_compra(id),
    INDEX idx_fecha (fecha_recepcion)
);

INSERT INTO proveedores (nombre, ruc, direccion, telefono, email, estado) VALUES
('Distribuidora Central SAC',   '20100123456', 'Av. Principal 123, Lima',      '01-234-5678',  'ventas@distribuidora.com',   1),
('Importaciones del Sur EIRL',  '20200234567', 'Jr. Comercio 456, Arequipa',   '054-567-8901', 'contacto@importaciones.com', 1),
('Mayorista Norte SRL',         '20300345678', 'Calle Mercado 789, Trujillo',  '044-789-0123', 'info@mayoristandnorte.com',  1),
('Suministros del Norte SAC',   '20500567890', 'Jr. Los Álamos 456, Chiclayo', '074-456-7890', 'contacto@suministrosnorte.com', 0);

INSERT INTO productos (codigo, nombre, descripcion, precio_compra, stock, categoria, proveedor_id, estado) VALUES
('PROD-001', 'Arroz Extra',            'Arroz de primera calidad 50kg',          45.00, 200, 'Abarrotes', 1, 1),
('PROD-002', 'Aceite de Soya 1L',      'Aceite vegetal de soya 1 litro',          8.50, 150, 'Abarrotes', 1, 1),
('PROD-003', 'Azúcar Rubia 50kg',      'Azúcar rubia de caña 50 kg',            130.00,  80, 'Abarrotes', 2, 1),
('PROD-004', 'Detergente 5kg',         'Detergente en polvo 5 kg',               22.00, 120, 'Limpieza',  2, 1),
('PROD-005', 'Papel Higiénico x4',     'Pack 4 rollos de papel higiénico',        6.50, 300, 'Limpieza',  3, 1),
('PROD-006', 'Fideos Spaghetti 500g',  'Fideos de trigo semolado 500g',           3.20, 500, 'Abarrotes', 1, 1),
('PROD-007', 'Leche Evaporada 400g',   'Leche evaporada entera lata 400g',        3.80, 300, 'Abarrotes', 1, 1),
('PROD-008', 'Atún en Conserva 170g',  'Atún en agua con sal lata 170g',          4.50, 250, 'Abarrotes', 2, 1),
('PROD-009', 'Sal de Mesa 1kg',        'Sal refinada yodada 1 kg',                1.20, 400, 'Abarrotes', 2, 1),
('PROD-010', 'Harina de Trigo 1kg',    'Harina de trigo sin preparar 1 kg',       2.90, 350, 'Abarrotes', 2, 1),
('PROD-011', 'Jabón de Lavar 230g',    'Jabón en barra para ropa 230g',           1.80, 600, 'Limpieza',  3, 1),
('PROD-012', 'Lejía 1L',               'Lejía doméstica concentrada 1 litro',     2.50, 280, 'Limpieza',  3, 1),
('PROD-013', 'Limpiatodo 500ml',       'Limpiador multiusos en spray 500ml',      4.10, 200, 'Limpieza',  3, 1),
('PROD-014', 'Galletas Soda x6',       'Pack 6 paquetes de galletas soda',        5.60, 320, 'Abarrotes', 1, 1),
('PROD-015', 'Aceite Vegetal 5L',      'Aceite vegetal multiusos 5 litros',      28.00, 180, 'Abarrotes', 1, 1),
('PROD-016', 'Margarina 500g',         'Margarina vegetal en pote 500g',          5.50,   0, 'Abarrotes', 1, 0),
('PROD-017', 'Vinagre 500ml',          'Vinagre de mesa blanco 500ml',            2.10,   0, 'Abarrotes', 2, 0),
('PROD-018', 'Cera para Pisos 1L',     'Cera líquida para pisos 1 litro',         8.90,   0, 'Limpieza',  3, 0);
