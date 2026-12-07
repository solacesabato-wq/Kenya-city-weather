Kenya-Weather-Pipeline

# End-to-End Data Engineering Project | API → Python ETL → PostgreSQL

1. Project Overview

The Kenya City Weather Pipeline is an end-to-end data engineering project that extracts historical weather data from the Open-Meteo API, transforms and validates the data using Python, and loads it into a PostgreSQL database hosted on Aiven.
The project focuses on building an automated, incremental ETL (Extract, Transform, Load) pipeline that collects daily weather information for five major Kenyan towns:

- Nairobi
- Mombasa
- Kisumu
- Nakuru
- Eldoret

The pipeline is designed to ensure data quality, prevent duplicate records, handle API failures, and maintain a record of every pipeline execution.

The final dataset is organised into a dimensional data warehouse using a star schema, allowing analysts to answer business questions about rainfall patterns, rainy days and temperature variations across Kenyan towns.

2. Business Problem

An agricultural advisory company wants to provide farmers and county officers with reliable weather insights to support agricultural planning and decision-making.

Currently, staff manually check weather websites for individual towns and dates. This process is time-consuming and makes it difficult to analyse historical weather patterns.

The company requires an automated data pipeline that can collect, clean, validate and store historical weather data in a centralised database.

#Business Questions

The pipeline should enable the business to answer:

a. Which Kenyan town received the most rainfall each month?
b. How many rainy days did each town experience during the long rainy season (March–May) and short rainy season (October–December)?
c. What were the hottest and coldest recorded days in each town?

3. Project Objectives

The main objectives are to:

- Extract geographical information for five Kenyan towns using an API.
- Retrieve daily historical weather data.
- Transform API responses from column-based structures into individual daily records.
- Clean and validate weather measurements.
- Calculate average temperatures and identify rainy days.
- Build a PostgreSQL star schema.
- Implement incremental loading using database watermarks.
- Prevent duplicate records using PostgreSQL UPSERT operations.
- Capture rejected records for data quality monitoring.
- Maintain execution logs for successful and failed pipeline runs.
- Schedule the pipeline for automatic daily execution.
- Answer business questions using SQL.

4. Technologies Used

| Technology - Purpose |

| Python - ETL development and orchestration |
| Requests - REST API integration |
| Pandas - Data inspection and analysis |
| psycopg2 - PostgreSQL database connectivity |
| python-dotenv - Environment variable management |
| PostgreSQL - Data warehouse |
| Aiven - Cloud-hosted PostgreSQL |
| SQL - Data modelling and analytical queries |
| VS Code - Development environment |
| Python Logging - Pipeline monitoring |
| Windows Task Scheduler - Cron | Automated execution |
| Git and GitHub - Version control and project documentation |

5. Data Sources

The project uses two APIs provided by Open-Meteo.

 5.1 Geocoding API

Endpoint:

https://geocoding-api.open-meteo.com/v1/search

The Geocoding API retrieves geographical information for each town.

Information collected includes:

- City ID
- Town name
- County
- Latitude
- Longitude
- Elevation
- Population

The API request is filtered using `countryCode=KE` to retrieve Kenyan locations.

 5.2 Historical Weather API

Endpoint:

https://archive-api.open-meteo.com/v1/archive

The Historical Weather API retrieves daily weather measurements using the geographical coordinates obtained from the Geocoding API.

Weather variables collected:

| API Variable  Description |

| temperature_2m_max - Maximum daily temperature (°C) |
| temperature_2m_min - Minimum daily temperature (°C) |
| precipitation_sum - Total daily precipitation (mm) |
| rain_sum - Total daily rainfall (mm) |
| wind_speed_10m_max - Maximum daily wind speed (km/h) |

All weather data is requested using the `Africa/Nairobi` timezone.

**Data availability:** Historical weather data has an approximate five-day publication delay. The pipeline therefore only requests data up to today minus five days.

6. Project Architecture

The pipeline follows a modular ETL architecture.

                  DATA SOURCES
                       |
             +---------+---------+
             |                   |
       Geocoding API       Historical Weather API
             |                   |
             +---------+---------+
                       |
                       v
                 EXTRACTION
                  extract.py
                       |
                       v
                TRANSFORMATION
                 transform.py
                       |
             +---------+---------+
             |                   |
        Valid Records       Rejected Records
             |                   |
             v                   v
                 LOADING
                  load.py
                       |
                       v
              PostgreSQL on Aiven
                       |
          +------------+------------+
          |            |            |
          v            v            v
       dim_city     dim_date    fact_daily_weather
          |
          +----------------------------+
                       |
              Control Tables
                       |
             +---------+---------+
             |         |         |
             v         v         v
          Watermark  Rejected   ETL Run
                      Records     Log
                       |
                       v
                pipeline.py
                       |
                       v
               Daily Scheduler
```

# ETL Process

**Extract**

- Retrieve town coordinates using the Geocoding API.
- Retrieve historical weather data for each town.
- Use request timeouts and exponential backoff retries.
- Continue processing other towns if one town fails.

**Transform**

- Reshape API column-based responses into daily records.
- Calculate average temperature.
- Identify rainy days.
- Build the date dimension.
- Validate records and capture rejected data.
- Round numerical measurements to one decimal place.

**Load**

- Load city and date dimensions.
- Load valid weather records into the fact table.
- Store rejected records separately.
- Perform UPSERT operations to prevent duplicates.
- Update watermarks within the database transaction.

7. Database Design

The project uses a star schema consisting of two dimension tables and one fact table.

 7.1 dim_city

Stores geographical information about the five Kenyan towns.

| Column - Description |

| city_id - Primary key from Geocoding API |
| name - Town name |
| county - County |
| latitude - Geographical latitude |
| longitude - Geographical longitude |
| elevation - Elevation |
| population - Population |

 7.2 dim_date

Stores calendar attributes generated using Python.

| Column - Description |

| date - Primary key |
| year - Calendar year |
| month - Month number |
| month_name - Month name |
| day_of_week - Day of the week |
| is_weekend - Weekend indicator |
| season - Kenyan rainy season |

Kenyan seasonal classification:

- Long rains: March–May.
- Short rains: October–December.
- Dry season: All other months.

 7.3 fact_daily_weather

Stores daily weather measurements for each town.

| Column - Description |

| city_id - Foreign key to dim_city |
| weather_date - Foreign key to dim_date |
| temp_max - Maximum temperature |
| temp_min - Minimum temperature |
| temp_avg - Average temperature |
| precipitation - Total precipitation |
| rain - Total rainfall |
| wind_max - Maximum wind speed |
| is_rainy_day - Rainy-day indicator |
| loaded_at - Database load timestamp |

The fact table uses a composite primary key:

--> PRIMARY KEY (city_id, weather_date)

This ensures that each town has only one weather record per date.

 7.4 Control and Monitoring Tables

Three additional tables support pipeline operations.

| Table - Purpose |

| etl_watermark - Stores the last processed date for each town |
| rejected_records - Stores invalid weather records and rejection reasons |
| etl_run_log - Records pipeline execution details and status |

8. Data Transformation and Quality Checks

The pipeline performs several transformation and validation operations.

# Derived Fields

**Average Temperature**

"python
temp_avg = (temp_max + temp_min) / 2
"

**Rainy Day Indicator**

"python
is_rainy_day = precipitation >= 1
"

A day is classified as rainy when total precipitation is at least 1 mm.

# Data Quality Rules

The pipeline rejects records when:

1. A required weather value is missing.
2. Maximum temperature is below minimum temperature.
3. A temperature is outside the range of -5°C to 50°C.
4. Precipitation is negative.
5. The same town and date appear more than once in a batch.

Rejected records are stored in 'rejected_records' with the corresponding rejection reason.

Valid records are loaded into 'fact_daily_weather'.

9. Incremental Loading and Watermarks

The pipeline uses incremental loading to avoid extracting the entire historical dataset every day.

# Initial Load (Backfill)

On the first execution, the pipeline retrieves weather data from:

'2025-01-01' to 'Today - 5 days'

# Subsequent Loads

For subsequent executions, the pipeline reads the last processed date from 'etl_watermark'.

The next extraction starts from:

'Last processed date + 1 day'

The extraction ends at:

'Today - 5 days'

Each town has an independent watermark.

# Idempotency

PostgreSQL 'ON CONFLICT' operations are used to insert new records or update existing records.

The composite key '(city_id, weather_date)' ensures that rerunning the pipeline does not create duplicate weather records.

# Transaction Management

The following operations are performed within one database transaction:

- Loading the city dimension.
- Loading the date dimension.
- Loading the weather fact table.
- Inserting rejected records.
- Updating watermarks.
- Recording successful or partially successful execution details.

Watermarks are only advanced after a successful transaction commit.

10. Project Structure

'text
kenya_weather_pipeline/
│
├── .env
├── .gitignore
├── requirements.txt
│
├── config.py
├── extract.py
├── transform.py
├── load.py
├── pipeline.py
│
├── sql/
│   ├── create_tables.sql
│   └── business_questions.sql
│
├── logs/
│   └── pipeline.log
│
└── README.md
'

# File Descriptions

| File - Responsibility |

| config.py - API URLs, town list, retry settings and configuration |
| extract.py - API requests, geocoding and historical weather extraction |
| transform.py - Data reshaping, calculations, validation and date dimension |
| load.py - PostgreSQL connection, table creation, UPSERTs and watermarks |
| pipeline.py - Main ETL orchestration, logging and run monitoring |
| create_tables.sql - Database table definitions |
| business_questions.sql - Analytical SQL queries |
| .env - Database connection credentials |
| requirements.txt - Python dependencies |
| logs/pipeline.log - Pipeline execution logs |

 11. Project Learning Outcomes

Through this project, I demonstrate practical understanding of:

- Building an end-to-end ETL pipeline using Python.
- Integrating REST APIs into a data engineering workflow.
- Working with JSON and nested API responses.
- Transforming column-oriented API data into structured records.
- Implementing data quality checks and validation.
- Designing relational databases using star schemas.
- Working with primary keys, foreign keys and composite keys.
- Loading data into PostgreSQL using UPSERT operations.
- Implementing incremental data extraction using watermarks.
- Managing database transactions and rollback operations.
- Implementing logging, error handling and pipeline monitoring.
- Scheduling automated ETL jobs.
- Writing analytical SQL queries for business reporting.

12. Future Enhancements

Potential improvements include:

- Adding additional Kenyan towns through command-line arguments.
- Implementing a full-refresh option.
- Creating a monthly aggregated weather fact table.
- Reloading the last three days to capture late-arriving or revised weather data.
- Integrating Power BI for interactive weather dashboards.
- Introducing automated data quality monitoring and alerting.

13. Acknowledgements and References

Weather data is provided by Open-Meteo.

- [Open-Meteo Historical Weather API Documentation](https://open-meteo.com/en/docs/historical-weather-api)
- [Open-Meteo Geocoding API Documentation](https://open-meteo.com/en/docs/geocoding-api)

Open-Meteo provides free API access for non-commercial use.

**Project:** Kenya City Weather Pipeline  
**Domain:** Data Engineering | ETL | Weather Analytics  
**Database:** PostgreSQL on Aiven  
**Language:** Python  
**Architecture:** Incremental API-to-PostgreSQL ETL  
**Author:** Solace  
**Year:** 2026
