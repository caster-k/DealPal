-- DealPal initial PostgreSQL schema. Apply with python -m app.migrate.

CREATE TABLE products (
	id VARCHAR(32) NOT NULL, 
	identity_key VARCHAR(64) NOT NULL, 
	title VARCHAR(400) NOT NULL, 
	brand VARCHAR(80) NOT NULL, 
	family VARCHAR(120), 
	model_number VARCHAR(120), 
	category VARCHAR(40) NOT NULL, 
	condition VARCHAR(30) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (identity_key)
);

CREATE INDEX ix_products_category ON products (category);

CREATE INDEX ix_products_is_demo ON products (is_demo);

CREATE INDEX ix_products_brand ON products (brand);

CREATE TABLE retailers (
	id VARCHAR(100) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	domain VARCHAR(200) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE scraping_jobs (
	id VARCHAR(32) NOT NULL, 
	source VARCHAR(100) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	imported INTEGER NOT NULL, 
	errors JSON NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE listings (
	id VARCHAR(32) NOT NULL, 
	product_id VARCHAR(32) NOT NULL, 
	retailer_id VARCHAR(100) NOT NULL, 
	source_url VARCHAR(1000) NOT NULL, 
	title VARCHAR(400) NOT NULL, 
	image_url VARCHAR(1000), 
	price NUMERIC(12, 2), 
	currency VARCHAR(3) NOT NULL, 
	availability VARCHAR(30) NOT NULL, 
	warranty VARCHAR(200), 
	quality VARCHAR(30) NOT NULL, 
	checked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (retailer_id, source_url, product_id), 
	CHECK (price IS NULL OR price > 0), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(retailer_id) REFERENCES retailers (id)
);

CREATE INDEX ix_listings_product_id ON listings (product_id);

CREATE TABLE product_specifications (
	product_id VARCHAR(32) NOT NULL, 
	values JSON NOT NULL, 
	PRIMARY KEY (product_id), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
);

CREATE TABLE price_observations (
	id SERIAL NOT NULL, 
	listing_id VARCHAR(32) NOT NULL, 
	price NUMERIC(12, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	observed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (listing_id, observed_at), 
	FOREIGN KEY(listing_id) REFERENCES listings (id) ON DELETE CASCADE
);

CREATE INDEX ix_history_listing_time ON price_observations (listing_id, observed_at);
