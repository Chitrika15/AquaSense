"""
Machine Learning utilities for water scarcity zone detection.

This module implements K-Means clustering to identify and classify
water-scarce regions based on multiple features.
"""

import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
import logging

from .data_processor import export_to_dataframe

logger = logging.getLogger(__name__)


def detect_scarcity_zones(queryset, n_clusters=3):
    """
    Detect water scarcity zones using K-Means clustering.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        n_clusters: Number of clusters (default: 3 for high/medium/low scarcity)
        
    Returns:
        dict: Clustering results including zone assignments and statistics
    """
    df = export_to_dataframe(queryset)
    
    if len(df) < n_clusters * 2:
        return {
            'error': f'Insufficient data for clustering. Need at least {n_clusters * 2} records.',
            'zone_distribution': {},
            'high_scarcity_zones': [],
        }
    
    # Features for clustering
    features = [
        'shortage_percentage',
        'wastage_percentage',
        'groundwater_level',
        'reservoir_level',
        'supply_demand_gap'
    ]
    
    # Calculate supply-demand gap if not present
    if 'supply_demand_gap' not in df.columns:
        df['supply_demand_gap'] = df['water_supply_mld'] - df['water_consumption_mld']
    
    # Prepare feature matrix
    available_features = [f for f in features if f in df.columns]
    X = df[available_features].copy()
    
    # Handle missing values
    X = X.fillna(X.mean())
    
    # Standardize features for better clustering
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Apply K-Means clustering
    kmeans = KMeans(
        n_clusters=n_clusters,
        random_state=42,
        n_init=10,
        max_iter=300
    )
    
    cluster_labels = kmeans.fit_predict(X_scaled)
    df['cluster'] = cluster_labels
    
    # Calculate silhouette score for cluster quality
    if len(set(cluster_labels)) > 1:
        silhouette = silhouette_score(X_scaled, cluster_labels)
    else:
        silhouette = 0
    
    # Analyze cluster characteristics
    cluster_stats = analyze_clusters(df, available_features)
    
    # Classify clusters by scarcity level
    scarcity_classification = classify_scarcity_levels(cluster_stats)
    df['scarcity_level'] = df['cluster'].map(scarcity_classification)
    
    # Aggregate by region
    region_scarcity = aggregate_region_scarcity(df)
    
    # Identify high scarcity zones
    high_scarcity_zones = get_high_scarcity_zones(df)
    
    # Zone distribution
    zone_distribution = df['scarcity_level'].value_counts().to_dict()
    
    # Prepare cluster data for visualization
    cluster_data = prepare_cluster_visualization_data(df, available_features)
    
    return {
        'cluster_stats': cluster_stats,
        'scarcity_classification': scarcity_classification,
        'zone_distribution': zone_distribution,
        'region_scarcity': region_scarcity,
        'high_scarcity_zones': high_scarcity_zones,
        'silhouette_score': round(silhouette, 3),
        'cluster_data': cluster_data,
        'features_used': available_features,
        'n_clusters': n_clusters,
    }


def analyze_clusters(df, features):
    """
    Calculate statistics for each cluster.
    
    Args:
        df: DataFrame with cluster assignments
        features: List of feature columns used
        
    Returns:
        dict: Statistics for each cluster
    """
    cluster_stats = {}
    
    for cluster_id in df['cluster'].unique():
        cluster_data = df[df['cluster'] == cluster_id]
        
        stats = {
            'count': len(cluster_data),
            'percentage': round(len(cluster_data) / len(df) * 100, 2),
        }
        
        # Calculate mean for each feature
        for feature in features:
            if feature in cluster_data.columns:
                stats[f'{feature}_mean'] = round(cluster_data[feature].mean(), 2)
                stats[f'{feature}_std'] = round(cluster_data[feature].std(), 2)
        
        # Cities and regions in cluster
        stats['cities'] = cluster_data['city'].unique().tolist()
        stats['regions'] = cluster_data['region'].unique().tolist()
        
        cluster_stats[int(cluster_id)] = stats
    
    return cluster_stats


def classify_scarcity_levels(cluster_stats):
    """
    Classify clusters into scarcity levels based on their characteristics.
    
    Args:
        cluster_stats: Dictionary of cluster statistics
        
    Returns:
        dict: Mapping of cluster IDs to scarcity levels
    """
    # Calculate a scarcity score for each cluster
    # Higher shortage%, higher wastage%, lower reservoir = higher scarcity
    scarcity_scores = {}
    
    for cluster_id, stats in cluster_stats.items():
        score = 0
        
        # Higher shortage percentage = higher scarcity
        shortage = stats.get('shortage_percentage_mean', 0)
        score += shortage * 2
        
        # Higher wastage = worse situation
        wastage = stats.get('wastage_percentage_mean', 0)
        score += wastage
        
        # Lower reservoir level = higher scarcity
        reservoir = stats.get('reservoir_level_mean', 50)
        score += (100 - reservoir)
        
        # Negative supply-demand gap = higher scarcity
        gap = stats.get('supply_demand_gap_mean', 0)
        if gap < 0:
            score += abs(gap) * 10
        
        scarcity_scores[cluster_id] = score
    
    # Sort clusters by scarcity score
    sorted_clusters = sorted(scarcity_scores.items(), key=lambda x: x[1], reverse=True)
    
    # Assign levels based on ranking
    levels = ['High Scarcity', 'Medium Scarcity', 'Low Scarcity']
    classification = {}
    
    for i, (cluster_id, _) in enumerate(sorted_clusters):
        if i < len(levels):
            classification[cluster_id] = levels[i]
        else:
            classification[cluster_id] = levels[-1]
    
    return classification


def aggregate_region_scarcity(df):
    """
    Aggregate scarcity levels by region.
    
    Args:
        df: DataFrame with scarcity level assignments
        
    Returns:
        dict: Region-wise scarcity summary
    """
    region_data = df.groupby('region').agg({
        'shortage_percentage': 'mean',
        'wastage_percentage': 'mean',
        'reservoir_level': 'mean',
        'scarcity_level': lambda x: x.mode().iloc[0] if len(x) > 0 else 'Unknown',
        'city': 'first',
    }).round(2)
    
    return region_data.to_dict('index')


def get_high_scarcity_zones(df):
    """
    Identify regions with high scarcity levels.
    
    Args:
        df: DataFrame with scarcity level assignments
        
    Returns:
        list: List of high scarcity zone details
    """
    high_scarcity = df[df['scarcity_level'] == 'High Scarcity']
    
    if len(high_scarcity) == 0:
        return []
    
    zones = high_scarcity.groupby(['city', 'region']).agg({
        'shortage_percentage': 'mean',
        'wastage_percentage': 'mean',
        'reservoir_level': 'mean',
        'groundwater_level': 'mean',
        'date': ['min', 'max'],
    }).round(2)
    
    zone_list = []
    for (city, region), row in zones.iterrows():
        zone_list.append({
            'city': city,
            'region': region,
            'avg_shortage': row[('shortage_percentage', 'mean')],
            'avg_wastage': row[('wastage_percentage', 'mean')],
            'avg_reservoir': row[('reservoir_level', 'mean')],
            'avg_groundwater': row[('groundwater_level', 'mean')],
            'data_from': str(row[('date', 'min')]),
            'data_to': str(row[('date', 'max')]),
        })
    
    # Sort by shortage percentage
    zone_list.sort(key=lambda x: x['avg_shortage'], reverse=True)
    
    return zone_list


def prepare_cluster_visualization_data(df, features):
    """
    Prepare data for cluster visualization.
    
    Args:
        df: DataFrame with cluster assignments
        features: List of feature columns
        
    Returns:
        dict: Data formatted for Plotly visualization
    """
    # Use first two features for 2D visualization
    if len(features) >= 2:
        x_feature = features[0]
        y_feature = features[1]
    else:
        return {}
    
    cluster_colors = {
        'High Scarcity': 'red',
        'Medium Scarcity': 'orange',
        'Low Scarcity': 'green',
    }
    
    traces = []
    for level in ['High Scarcity', 'Medium Scarcity', 'Low Scarcity']:
        level_data = df[df['scarcity_level'] == level]
        
        if len(level_data) > 0:
            traces.append({
                'x': level_data[x_feature].tolist(),
                'y': level_data[y_feature].tolist(),
                'text': level_data.apply(
                    lambda r: f"{r['city']} - {r['region']}", axis=1
                ).tolist(),
                'name': level,
                'color': cluster_colors.get(level, 'gray'),
            })
    
    return {
        'traces': traces,
        'x_label': x_feature.replace('_', ' ').title(),
        'y_label': y_feature.replace('_', ' ').title(),
    }


def find_optimal_clusters(queryset, max_clusters=6):
    """
    Find optimal number of clusters using elbow method and silhouette score.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        max_clusters: Maximum number of clusters to test
        
    Returns:
        dict: Optimal cluster analysis results
    """
    df = export_to_dataframe(queryset)
    
    features = ['shortage_percentage', 'wastage_percentage', 'reservoir_level']
    X = df[features].fillna(df[features].mean())
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    inertias = []
    silhouette_scores = []
    
    for k in range(2, min(max_clusters + 1, len(df))):
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        kmeans.fit(X_scaled)
        inertias.append(kmeans.inertia_)
        silhouette_scores.append(silhouette_score(X_scaled, kmeans.labels_))
    
    # Find optimal k (highest silhouette score)
    optimal_k = silhouette_scores.index(max(silhouette_scores)) + 2
    
    return {
        'optimal_clusters': optimal_k,
        'inertias': inertias,
        'silhouette_scores': silhouette_scores,
        'k_values': list(range(2, min(max_clusters + 1, len(df)))),
    }
