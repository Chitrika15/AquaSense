"""
Data processing utilities for handling uploaded datasets.

This module provides functions for parsing CSV/Excel files,
validating data schema, and transforming records for database storage.
"""

import pandas as pd
import numpy as np
from datetime import datetime
import logging
from ..models import WaterData, Dataset

logger = logging.getLogger(__name__)

# Expected columns in the uploaded dataset
REQUIRED_COLUMNS = [
    'city',
    'date',
    'water_supply_mld',
    'water_consumption_mld',
    'rainfall_mm',
    'population_density',
    'groundwater_level',
    'reservoir_level',
    'shortage_percentage',
    'wastage_percentage',
    'region',
]

# Column data types for validation
COLUMN_TYPES = {
    'city': str,
    'date': 'datetime',
    'water_supply_mld': float,
    'water_consumption_mld': float,
    'rainfall_mm': float,
    'population_density': float,
    'groundwater_level': float,
    'reservoir_level': float,
    'shortage_percentage': float,
    'wastage_percentage': float,
    'region': str,
}


def process_uploaded_file(dataset):
    """
    Process an uploaded dataset file and store records in the database.
    
    Args:
        dataset: Dataset model instance with the uploaded file
        
    Returns:
        dict: Processing result with success status, record count, and any errors
    """
    try:
        file_path = dataset.file.path
        file_extension = file_path.split('.')[-1].lower()
        
        # Read the file based on extension
        if file_extension == 'csv':
            df = pd.read_csv(file_path)
        elif file_extension in ['xlsx', 'xls']:
            df = pd.read_excel(file_path)
        else:
            return {
                'success': False,
                'error': f"Unsupported file format: {file_extension}"
            }
        
        # Validate schema
        validation_result = validate_schema(df)
        if not validation_result['valid']:
            return {
                'success': False,
                'error': validation_result['error']
            }
        
        # Clean and transform data
        df = clean_dataframe(df)
        
        # Convert to records and save
        records_created = save_records(df, dataset)
        
        # Extract metadata
        cities = df['city'].unique().tolist()
        date_range = (
            df['date'].min().date() if pd.notna(df['date'].min()) else None,
            df['date'].max().date() if pd.notna(df['date'].max()) else None
        )
        
        logger.info(f"Successfully processed {records_created} records from {dataset.name}")
        
        return {
            'success': True,
            'record_count': records_created,
            'cities': cities,
            'date_range': date_range,
        }
        
    except Exception as e:
        logger.exception(f"Error processing file: {dataset.file.name}")
        return {
            'success': False,
            'error': str(e)
        }


def validate_schema(df):
    """
    Validate that the dataframe contains all required columns.
    
    Args:
        df: pandas DataFrame to validate
        
    Returns:
        dict: Validation result with 'valid' boolean and optional 'error' message
    """
    # Normalize column names (lowercase, strip whitespace)
    df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
    
    # Check for required columns
    missing_columns = set(REQUIRED_COLUMNS) - set(df.columns)
    
    if missing_columns:
        return {
            'valid': False,
            'error': f"Missing required columns: {', '.join(missing_columns)}"
        }
    
    # Check for empty dataframe
    if len(df) == 0:
        return {
            'valid': False,
            'error': "The uploaded file contains no data rows."
        }
    
    return {'valid': True}


def clean_dataframe(df):
    """
    Clean and transform the dataframe for database storage.
    
    Args:
        df: pandas DataFrame to clean
        
    Returns:
        pandas DataFrame: Cleaned dataframe
    """
    # Normalize column names
    df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
    
    # Keep only required columns
    df = df[REQUIRED_COLUMNS].copy()
    
    # Convert date column
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    
    # Remove rows with invalid dates
    df = df.dropna(subset=['date'])
    
    # Clean string columns
    df['city'] = df['city'].str.strip().str.title()
    df['region'] = df['region'].str.strip().str.title()
    
    # Convert numeric columns and handle missing values
    numeric_columns = [
        'water_supply_mld', 'water_consumption_mld', 'rainfall_mm',
        'population_density', 'groundwater_level', 'reservoir_level',
        'shortage_percentage', 'wastage_percentage'
    ]
    
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        # Fill missing numeric values with 0 or column mean where appropriate
        if col in ['rainfall_mm']:
            df[col] = df[col].fillna(0)
        else:
            df[col] = df[col].fillna(df[col].mean())
    
    # Ensure percentages are within valid range
    percentage_columns = ['shortage_percentage', 'wastage_percentage', 'reservoir_level']
    for col in percentage_columns:
        df[col] = df[col].clip(0, 100)
    
    # Remove duplicate records (same city, region, date)
    df = df.drop_duplicates(subset=['city', 'region', 'date'], keep='last')
    
    return df


def save_records(df, dataset):
    """
    Save dataframe records to the WaterData model.
    
    Args:
        df: Cleaned pandas DataFrame
        dataset: Dataset model instance
        
    Returns:
        int: Number of records created
    """
    records_created = 0
    batch_size = 1000
    records_to_create = []
    
    for _, row in df.iterrows():
        record = WaterData(
            dataset=dataset,
            city=row['city'],
            region=row['region'],
            date=row['date'].date(),
            water_supply_mld=row['water_supply_mld'],
            water_consumption_mld=row['water_consumption_mld'],
            rainfall_mm=row['rainfall_mm'],
            population_density=row['population_density'],
            groundwater_level=row['groundwater_level'],
            reservoir_level=row['reservoir_level'],
            shortage_percentage=row['shortage_percentage'],
            wastage_percentage=row['wastage_percentage'],
        )
        records_to_create.append(record)
        
        # Batch insert for performance
        if len(records_to_create) >= batch_size:
            WaterData.objects.bulk_create(records_to_create, ignore_conflicts=True)
            records_created += len(records_to_create)
            records_to_create = []
    
    # Insert remaining records
    if records_to_create:
        WaterData.objects.bulk_create(records_to_create, ignore_conflicts=True)
        records_created += len(records_to_create)
    
    return records_created


def export_to_dataframe(queryset):
    """
    Convert a WaterData queryset to a pandas DataFrame for analysis.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        
    Returns:
        pandas DataFrame
    """
    data = list(queryset.values(
        'city', 'region', 'date', 'water_supply_mld', 'water_consumption_mld',
        'rainfall_mm', 'population_density', 'groundwater_level',
        'reservoir_level', 'shortage_percentage', 'wastage_percentage'
    ))
    
    df = pd.DataFrame(data)
    
    if len(df) > 0:
        df['date'] = pd.to_datetime(df['date'])
        df['month'] = df['date'].dt.month
        df['year'] = df['date'].dt.year
        df['supply_demand_gap'] = df['water_supply_mld'] - df['water_consumption_mld']
    
    return df
