DROP SCHEMA IF EXISTS public CASCADE;
CREATE SCHEMA public;
SET search_path TO public;

SET client_encoding='UTF8';
SET standard_conforming_strings=on;

CREATE TABLE neighbourhood (
	neighbourhood_id 		NUMERIC,
	neighbourhood			TEXT,
	neighbourhood_cleansed 		TEXT,
	neighbourhood_group_cleansed 	INT,
	PRIMARY KEY(neighbourhood_id)
);
CREATE TABLE host (
	host_id 			BIGINT,
	host_url 			TEXT,
	host_name 			TEXT,
	host_since			DATE,
	host_location 			TEXT,
	host_about 			TEXT,
	host_response_time 		TEXT,
	host_response_rate 		TEXT,
	host_acceptance_rate 		TEXT,
	host_is_superhost 		BOOL,
	host_thumbnail_url 		TEXT,
	host_picture_url 		TEXT,
	host_neighbourhood 		TEXT,
	host_listings_count 		INT,
	host_total_listings_count 	INT,
	host_verifications		TEXT,
	host_has_profile_pic 		BOOL,
	host_identity_verified 		BOOL,
	PRIMARY KEY(host_id)
);
CREATE TABLE property (
	property_id 		BIGINT NOT NULL,
	listing_url 		TEXT,
	scrape_id 		BIGINT,
	last_scraped 		DATE,
	source 			TEXT,
	host_id 		BIGINT NOT NULL,
	neighbourhood_id 	NUMERIC NOT NULL,
	name 			TEXT,
	description 		TEXT,
	neighborhood_overview 	TEXT,
	picture_url 		TEXT,
	latitude 		DOUBLE PRECISION,
	longitude 		DOUBLE PRECISION,
	price 			NUMERIC,
	property_type 		TEXT,
	room_type 		TEXT,
	accommodates 		INT,
	bathrooms_text 		TEXT,
	bedrooms 		INT,
	beds 			INT,
	PRIMARY KEY(property_id),
	FOREIGN KEY (host_id) REFERENCES host(host_id),
	FOREIGN KEY (neighbourhood_id) REFERENCES neighbourhood(neighbourhood_id)
);
CREATE TABLE amenity (
	property_id 			BIGINT,
	amenity_name 			TEXT,
	PRIMARY KEY (property_id, amenity_name),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);

CREATE TABLE app_user (
	user_id	BIGINT,
	user_name	TEXT,
	PRIMARY KEY(user_id)
);

CREATE TABLE availability (
	property_id 		BIGINT,
	has_availability 	BOOL,
	availability_30 	INT,
	availability_60 	INT,
	availability_90 	INT,
	availability_365 	INT,
	PRIMARY KEY(property_id),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);

CREATE TABLE calendar (
	property_id 			BIGINT,
	date	 			DATE,
	available 			BOOL,
	price 				NUMERIC,
	adjusted_price 			NUMERIC,
	minimum_nights 			INT,
	maximum_nights 			INT,
	PRIMARY KEY (property_id, date),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);

CREATE TABLE estimation (
	property_id 			BIGINT,
	estimated_occupancy_l365d 	NUMERIC,
	estimated_revenue_l365d 	NUMERIC,
	PRIMARY KEY(property_id),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);

CREATE TABLE review (
	review_id 			BIGINT,
	property_id 			BIGINT NOT NULL,
	review_date 			DATE,
	user_id 			BIGINT NOT NULL,
	comments 			TEXT,
	PRIMARY KEY (review_id),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE, 
	FOREIGN KEY (user_id) REFERENCES app_user(user_id)
);

CREATE TABLE review_score (
	property_id 			BIGINT,
	number_of_reviews 		INT,
	review_scores_rating 		NUMERIC(3, 2),
	review_scores_accuracy 		NUMERIC(3, 2),
	review_scores_cleanliness 	NUMERIC(3, 2),
	review_scores_checkin 		NUMERIC(3, 2),
	review_scores_communication 	NUMERIC(3, 2),
	review_scores_location 		NUMERIC(3, 2),
	PRIMARY KEY(property_id),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);

CREATE TABLE stay (
	property_id 		BIGINT,
	minimum_nights 		INT,
	maximum_nights 		INT,
	PRIMARY KEY(property_id),
	FOREIGN KEY (property_id) REFERENCES property(property_id) ON DELETE CASCADE
);


CREATE TABLE Accounts (
    account_id SERIAL,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(account_id)
);

CREATE TABLE LoginEvent (
    event_id SERIAL,
    account_id INT,
    event_type TEXT CHECK (event_type IN ('LOGIN', 'OPEN')),
    event_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_success BOOLEAN,
    PRIMARY KEY(event_id),
    FOREIGN KEY (account_id) REFERENCES Accounts(account_id)ON DELETE CASCADE
);

CREATE TABLE QueryHistory (
    history_id SERIAL,
    account_id INT NOT NULL,
    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    content_sql TEXT,
    note TEXT,
    PRIMARY KEY(history_id),
    FOREIGN KEY (account_id) REFERENCES Accounts(account_id)ON DELETE CASCADE
);

CREATE TABLE SearchPreset (
    preset_id SERIAL,
    account_id INT NOT NULL,
    preset_name TEXT,
    filter_data TEXT,
    PRIMARY KEY(preset_id),
    FOREIGN KEY (account_id) REFERENCES Accounts(account_id)ON DELETE CASCADE,
    UNIQUE (account_id,preset_name)
);