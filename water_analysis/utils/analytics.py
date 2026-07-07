"""
Analytics utilities for water data analysis.

This module provides statistical analysis functions, correlation calculations,
trend analysis, and aggregation functions for the dashboard.
"""

import pandas as pd
import numpy as np
from scipy import stats
from django.db.models import Avg, Sum, Min, Max, Count, StdDev
from django.db.models.functions import TruncMonth, ExtractYear, ExtractMonth
import logging

from .data_processor import export_to_dataframe

logger = logging.getLogger(__name__)


def calculate_statistics(queryset):
    """
    Calculate summary statistics for a water data queryset.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        
    Returns:
        dict: Dictionary containing various statistical measures
    """
    if not queryset.exists():
        return {
            'total_supply': 0,
            'total_consumption': 0,
            'avg_supply': 0,
            'avg_consumption': 0,
            'avg_shortage': 0,
            'avg_wastage': 0,
            'max_shortage': 0,
            'min_reservoir': 0,
            'supply_demand_balance': 0,
        }
    
    # Aggregate statistics from database
    stats = queryset.aggregate(
        total_supply=Sum('water_supply_mld'),
        total_consumption=Sum('water_consumption_mld'),
        avg_supply=Avg('water_supply_mld'),
        avg_consumption=Avg('water_consumption_mld'),
        avg_shortage=Avg('shortage_percentage'),
        avg_wastage=Avg('wastage_percentage'),
        max_shortage=Max('shortage_percentage'),
        min_reservoir=Min('reservoir_level'),
        avg_groundwater=Avg('groundwater_level'),
        avg_rainfall=Avg('rainfall_mm'),
    )
    
    # Calculate supply-demand balance
    total_supply = stats['total_supply'] or 0
    total_consumption = stats['total_consumption'] or 0
    
    if total_supply > 0:
        balance = ((total_supply - total_consumption) / total_supply) * 100
    else:
        balance = 0
    
    # Round values for display
    return {
        'total_supply': round(total_supply, 2),
        'total_consumption': round(total_consumption, 2),
        'avg_supply': round(stats['avg_supply'] or 0, 2),
        'avg_consumption': round(stats['avg_consumption'] or 0, 2),
        'avg_shortage': round(stats['avg_shortage'] or 0, 2),
        'avg_wastage': round(stats['avg_wastage'] or 0, 2),
        'max_shortage': round(stats['max_shortage'] or 0, 2),
        'min_reservoir': round(stats['min_reservoir'] or 0, 2),
        'avg_groundwater': round(stats['avg_groundwater'] or 0, 2),
        'avg_rainfall': round(stats['avg_rainfall'] or 0, 2),
        'supply_demand_balance': round(balance, 2),
    }


def calculate_correlations(queryset):
    """
    Calculate correlation coefficients between water metrics.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        
    Returns:
        dict: Correlation matrix and key insights
    """
    df = export_to_dataframe(queryset)
    
    if len(df) < 3:
        return {
            'matrix': {},
            'key_insights': [],
            'error': 'Insufficient data for correlation analysis'
        }
    
    # Select numeric columns for correlation
    numeric_cols = [
        'water_supply_mld', 'water_consumption_mld', 'rainfall_mm',
        'population_density', 'groundwater_level', 'reservoir_level',
        'shortage_percentage', 'wastage_percentage'
    ]
    
    # Filter to existing columns
    available_cols = [col for col in numeric_cols if col in df.columns]
    
    # Calculate correlation matrix
    corr_matrix = df[available_cols].corr()
    
    # Convert to dictionary format for JSON serialization
    matrix_dict = {}
    for col in corr_matrix.columns:
        matrix_dict[col] = {}
        for idx in corr_matrix.index:
            matrix_dict[col][idx] = round(corr_matrix.loc[idx, col], 3)
    
    # Extract key insights (strong correlations)
    key_insights = extract_correlation_insights(corr_matrix)
    
    return {
        'matrix': matrix_dict,
        'columns': available_cols,
        'key_insights': key_insights,
    }


def extract_correlation_insights(corr_matrix):
    """
    Extract meaningful insights from correlation matrix.
    
    Args:
        corr_matrix: pandas DataFrame correlation matrix
        
    Returns:
        list: List of insight dictionaries
    """
    insights = []
    threshold = 0.5  # Minimum absolute correlation to report
    
    # Get unique pairs (upper triangle)
    for i, col1 in enumerate(corr_matrix.columns):
        for j, col2 in enumerate(corr_matrix.columns):
            if i < j:  # Upper triangle only
                corr_value = corr_matrix.loc[col1, col2]
                
                if abs(corr_value) >= threshold:
                    # Determine relationship type
                    if corr_value > 0:
                        relationship = 'positive'
                        direction = 'increases with'
                    else:
                        relationship = 'negative'
                        direction = 'decreases with'
                    
                    # Determine strength
                    abs_corr = abs(corr_value)
                    if abs_corr >= 0.8:
                        strength = 'very strong'
                    elif abs_corr >= 0.6:
                        strength = 'strong'
                    else:
                        strength = 'moderate'
                    
                    # Format column names for display
                    col1_display = col1.replace('_', ' ').title()
                    col2_display = col2.replace('_', ' ').title()
                    
                    insights.append({
                        'variable1': col1_display,
                        'variable2': col2_display,
                        'correlation': round(corr_value, 3),
                        'strength': strength,
                        'relationship': relationship,
                        'description': f"{col1_display} {direction} {col2_display} ({strength} {relationship} correlation: {corr_value:.2f})"
                    })
    
    # Sort by absolute correlation value
    insights.sort(key=lambda x: abs(x['correlation']), reverse=True)
    
    return insights[:10]  # Return top 10 insights


def analyze_seasonal_trends(queryset):
    """
    Analyze seasonal patterns in water supply and consumption.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        
    Returns:
        dict: Seasonal trend analysis results
    """
    df = export_to_dataframe(queryset)
    
    if len(df) == 0:
        return {'error': 'No data available for analysis'}
    
    # Monthly aggregations
    monthly_stats = df.groupby('month').agg({
        'water_supply_mld': 'mean',
        'water_consumption_mld': 'mean',
        'rainfall_mm': 'mean',
        'shortage_percentage': 'mean',
        'groundwater_level': 'mean',
    }).round(2)
    
    # Convert to dictionary
    monthly_data = monthly_stats.to_dict('index')
    
    # Identify peak months
    peak_consumption_month = df.groupby('month')['water_consumption_mld'].mean().idxmax()
    peak_shortage_month = df.groupby('month')['shortage_percentage'].mean().idxmax()
    lowest_supply_month = df.groupby('month')['water_supply_mld'].mean().idxmin()
    
    # Seasonal classification
    seasons = {
        'summer': [3, 4, 5],        # March-May
        'monsoon': [6, 7, 8, 9],    # June-September
        'post_monsoon': [10, 11],   # October-November
        'winter': [12, 1, 2]        # December-February
    }
    
    seasonal_stats = {}
    for season, months in seasons.items():
        season_data = df[df['month'].isin(months)]
        if len(season_data) > 0:
            seasonal_stats[season] = {
                'avg_supply': round(season_data['water_supply_mld'].mean(), 2),
                'avg_consumption': round(season_data['water_consumption_mld'].mean(), 2),
                'avg_shortage': round(season_data['shortage_percentage'].mean(), 2),
                'avg_rainfall': round(season_data['rainfall_mm'].mean(), 2),
            }
    
    # Year-over-year trends
    yearly_stats = df.groupby('year').agg({
        'water_supply_mld': 'mean',
        'water_consumption_mld': 'mean',
        'shortage_percentage': 'mean',
    }).round(2)
    
    yearly_data = yearly_stats.to_dict('index')
    
    # Calculate trend direction
    if len(yearly_stats) >= 2:
        supply_trend = 'increasing' if yearly_stats['water_supply_mld'].iloc[-1] > yearly_stats['water_supply_mld'].iloc[0] else 'decreasing'
        consumption_trend = 'increasing' if yearly_stats['water_consumption_mld'].iloc[-1] > yearly_stats['water_consumption_mld'].iloc[0] else 'decreasing'
    else:
        supply_trend = 'insufficient data'
        consumption_trend = 'insufficient data'
    
    return {
        'monthly_data': monthly_data,
        'seasonal_stats': seasonal_stats,
        'yearly_data': yearly_data,
        'peak_consumption_month': int(peak_consumption_month),
        'peak_shortage_month': int(peak_shortage_month),
        'lowest_supply_month': int(lowest_supply_month),
        'supply_trend': supply_trend,
        'consumption_trend': consumption_trend,
    }


def compare_cities(cities, metrics):
    """
    Compare selected cities across specified metrics.
    
    Args:
        cities: List of city names to compare
        metrics: List of metric column names
        
    Returns:
        dict: Comparison data for each city and metric
    """
    from ..models import WaterData
    
    comparison = {}
    
    for city in cities:
        city_data = WaterData.objects.filter(city=city)
        
        if city_data.exists():
            city_stats = {}
            
            for metric in metrics:
                agg = city_data.aggregate(
                    avg=Avg(metric),
                    min=Min(metric),
                    max=Max(metric),
                )
                city_stats[metric] = {
                    'average': round(agg['avg'] or 0, 2),
                    'minimum': round(agg['min'] or 0, 2),
                    'maximum': round(agg['max'] or 0, 2),
                }
            
            # Calculate overall efficiency score
            avg_supply = city_data.aggregate(Avg('water_supply_mld'))['water_supply_mld__avg'] or 0
            avg_consumption = city_data.aggregate(Avg('water_consumption_mld'))['water_consumption_mld__avg'] or 0
            avg_wastage = city_data.aggregate(Avg('wastage_percentage'))['wastage_percentage__avg'] or 0
            
            if avg_supply > 0:
                efficiency = (1 - (avg_consumption / avg_supply) + (1 - avg_wastage / 100)) / 2 * 100
            else:
                efficiency = 0
            
            city_stats['efficiency_score'] = round(efficiency, 2)
            city_stats['record_count'] = city_data.count()
            
            comparison[city] = city_stats
    
    # Rank cities by efficiency
    sorted_cities = sorted(
        comparison.items(),
        key=lambda x: x[1].get('efficiency_score', 0),
        reverse=True
    )
    rankings = {city: rank + 1 for rank, (city, _) in enumerate(sorted_cities)}
    
    return {
        'cities': comparison,
        'rankings': rankings,
        'metrics_analyzed': metrics,
    }
