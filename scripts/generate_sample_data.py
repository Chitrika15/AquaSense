#!/usr/bin/env python
"""
Sample data generator for the Urban Water Analysis System.

This script generates realistic synthetic water data for testing
and demonstration purposes.

Usage:
    python scripts/generate_sample_data.py --records 5000 --output data/sample_data.csv
"""

import argparse
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os


# City configurations with realistic baseline values
CITY_CONFIGS = {
    'Chennai': {
        'regions': ['T. Nagar', 'Anna Nagar', 'Velachery', 'Tambaram', 'Adyar', 
                   'Mylapore', 'Nungambakkam', 'Guindy', 'Perambur', 'Royapuram'],
        'base_supply': 830,
        'base_consumption': 750,
        'population_density_range': (15000, 35000),
        'monsoon_boost': 1.4,
        'summer_stress': 0.7,
    },
    'Bengaluru': {
        'regions': ['Koramangala', 'Whitefield', 'Jayanagar', 'Indiranagar', 'HSR Layout',
                   'Electronic City', 'Marathahalli', 'Yelahanka', 'Hebbal', 'BTM Layout'],
        'base_supply': 1400,
        'base_consumption': 1350,
        'population_density_range': (12000, 28000),
        'monsoon_boost': 1.3,
        'summer_stress': 0.75,
    },
    'Hyderabad': {
        'regions': ['Banjara Hills', 'Jubilee Hills', 'Madhapur', 'Gachibowli', 'Kukatpally',
                   'Secunderabad', 'Begumpet', 'Hitec City', 'LB Nagar', 'Dilsukhnagar'],
        'base_supply': 1100,
        'base_consumption': 980,
        'population_density_range': (10000, 25000),
        'monsoon_boost': 1.35,
        'summer_stress': 0.72,
    },
    'Delhi': {
        'regions': ['Connaught Place', 'Karol Bagh', 'Dwarka', 'Rohini', 'Saket',
                   'Lajpat Nagar', 'Vasant Kunj', 'Mayur Vihar', 'Pitampura', 'Janakpuri'],
        'base_supply': 900,
        'base_consumption': 1100,
        'population_density_range': (20000, 40000),
        'monsoon_boost': 1.25,
        'summer_stress': 0.65,
    },
    'Mumbai': {
        'regions': ['Andheri', 'Bandra', 'Borivali', 'Dadar', 'Kurla',
                   'Malad', 'Powai', 'Thane', 'Vashi', 'Worli'],
        'base_supply': 3500,
        'base_consumption': 3200,
        'population_density_range': (25000, 50000),
        'monsoon_boost': 1.5,
        'summer_stress': 0.8,
    },
}


def get_seasonal_factors(month):
    """
    Return seasonal adjustment factors based on month.
    
    Args:
        month: Month number (1-12)
        
    Returns:
        dict: Factors for supply, consumption, rainfall, etc.
    """
    # Indian climate seasons
    if month in [6, 7, 8, 9]:  # Monsoon
        return {
            'rainfall_factor': random.uniform(150, 350),
            'supply_factor': 1.2,
            'consumption_factor': 0.9,
            'reservoir_base': 70,
            'groundwater_factor': 0.8,
        }
    elif month in [10, 11]:  # Post-monsoon
        return {
            'rainfall_factor': random.uniform(30, 100),
            'supply_factor': 1.15,
            'consumption_factor': 0.95,
            'reservoir_base': 80,
            'groundwater_factor': 0.9,
        }
    elif month in [12, 1, 2]:  # Winter
        return {
            'rainfall_factor': random.uniform(0, 20),
            'supply_factor': 1.0,
            'consumption_factor': 0.85,
            'reservoir_base': 65,
            'groundwater_factor': 1.0,
        }
    else:  # Summer (3, 4, 5)
        return {
            'rainfall_factor': random.uniform(0, 30),
            'supply_factor': 0.8,
            'consumption_factor': 1.2,
            'reservoir_base': 40,
            'groundwater_factor': 1.3,
        }


def generate_record(city, region, date, city_config):
    """
    Generate a single water data record.
    
    Args:
        city: City name
        region: Region name
        date: Date for the record
        city_config: Configuration dictionary for the city
        
    Returns:
        dict: Water data record
    """
    month = date.month
    seasonal = get_seasonal_factors(month)
    
    # Base values with regional variation
    region_factor = 0.8 + random.random() * 0.4  # 0.8 to 1.2
    
    # Calculate supply (MLD)
    base_supply = city_config['base_supply'] * region_factor / len(city_config['regions'])
    supply = base_supply * seasonal['supply_factor'] * random.uniform(0.9, 1.1)
    
    # Calculate consumption (MLD)
    base_consumption = city_config['base_consumption'] * region_factor / len(city_config['regions'])
    consumption = base_consumption * seasonal['consumption_factor'] * random.uniform(0.9, 1.1)
    
    # Rainfall (mm)
    rainfall = max(0, seasonal['rainfall_factor'] * random.uniform(0.5, 1.5))
    
    # Population density
    pop_low, pop_high = city_config['population_density_range']
    population_density = random.randint(pop_low, pop_high)
    
    # Groundwater level (meters below ground - higher = worse)
    groundwater_base = 8 + random.uniform(-2, 4)
    groundwater_level = groundwater_base * seasonal['groundwater_factor']
    
    # Reservoir level (percentage)
    reservoir_level = min(100, max(10, seasonal['reservoir_base'] + random.uniform(-15, 15)))
    
    # Calculate shortage percentage
    if supply >= consumption:
        shortage = 0
    else:
        shortage = ((consumption - supply) / consumption) * 100
    
    # Add some randomness to shortage
    shortage = max(0, shortage + random.uniform(-5, 10))
    
    # Wastage percentage (system losses)
    wastage = random.uniform(15, 40)  # Indian cities typically have 20-40% wastage
    
    return {
        'city': city,
        'region': region,
        'date': date.strftime('%Y-%m-%d'),
        'water_supply_mld': round(supply, 2),
        'water_consumption_mld': round(consumption, 2),
        'rainfall_mm': round(rainfall, 2),
        'population_density': population_density,
        'groundwater_level': round(groundwater_level, 2),
        'reservoir_level': round(reservoir_level, 2),
        'shortage_percentage': round(min(shortage, 50), 2),
        'wastage_percentage': round(wastage, 2),
    }


def generate_sample_data(num_records, start_date=None, end_date=None):
    """
    Generate sample water data records.
    
    Args:
        num_records: Number of records to generate
        start_date: Start date (default: 3 years ago)
        end_date: End date (default: today)
        
    Returns:
        pandas DataFrame: Generated data
    """
    if start_date is None:
        start_date = datetime.now() - timedelta(days=365*3)
    if end_date is None:
        end_date = datetime.now()
    
    # Calculate date range
    date_range = (end_date - start_date).days
    
    records = []
    cities = list(CITY_CONFIGS.keys())
    
    # Distribute records across cities and dates
    records_per_iteration = len(cities) * sum(len(c['regions']) for c in CITY_CONFIGS.values())
    iterations_needed = max(1, num_records // records_per_iteration)
    
    for _ in range(iterations_needed):
        # Pick a random date
        random_days = random.randint(0, date_range)
        current_date = start_date + timedelta(days=random_days)
        
        for city, config in CITY_CONFIGS.items():
            for region in config['regions']:
                record = generate_record(city, region, current_date, config)
                records.append(record)
                
                if len(records) >= num_records:
                    break
            if len(records) >= num_records:
                break
        if len(records) >= num_records:
            break
    
    # If we need more records, generate random ones
    while len(records) < num_records:
        city = random.choice(cities)
        config = CITY_CONFIGS[city]
        region = random.choice(config['regions'])
        random_days = random.randint(0, date_range)
        current_date = start_date + timedelta(days=random_days)
        
        record = generate_record(city, region, current_date, config)
        records.append(record)
    
    df = pd.DataFrame(records[:num_records])
    df = df.sort_values('date')
    
    return df


def main():
    parser = argparse.ArgumentParser(description='Generate sample water data for testing')
    parser.add_argument('--records', type=int, default=5000, help='Number of records to generate')
    parser.add_argument('--output', type=str, default='data/sample_water_data.csv', 
                        help='Output file path')
    parser.add_argument('--start-date', type=str, help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', type=str, help='End date (YYYY-MM-DD)')
    
    args = parser.parse_args()
    
    # Parse dates if provided
    start_date = datetime.strptime(args.start_date, '%Y-%m-%d') if args.start_date else None
    end_date = datetime.strptime(args.end_date, '%Y-%m-%d') if args.end_date else None
    
    print(f"Generating {args.records} sample records...")
    df = generate_sample_data(args.records, start_date, end_date)
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(args.output) or '.', exist_ok=True)
    
    # Save to file
    df.to_csv(args.output, index=False)
    print(f"Sample data saved to: {args.output}")
    
    # Print summary
    print("\nData Summary:")
    print(f"  Total records: {len(df)}")
    print(f"  Cities: {df['city'].nunique()}")
    print(f"  Regions: {df['region'].nunique()}")
    print(f"  Date range: {df['date'].min()} to {df['date'].max()}")
    print(f"\nColumn statistics:")
    print(df.describe())


if __name__ == '__main__':
    main()
