"""
Visualization utilities for creating charts and graphs.

This module provides functions to generate interactive Plotly visualizations
and static Matplotlib charts for the water analysis dashboard.
"""

import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import json
from django.db.models import Avg, Sum
from django.db.models.functions import TruncMonth, ExtractMonth, ExtractYear

from .data_processor import export_to_dataframe


def create_supply_demand_chart(queryset, return_data=False):
    """
    Create a bar chart comparing water supply and consumption.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        return_data: If True, return raw data instead of chart JSON
        
    Returns:
        str: Plotly chart JSON or dict of raw data
    """
    # Aggregate by city
    city_data = queryset.values('city').annotate(
        avg_supply=Avg('water_supply_mld'),
        avg_consumption=Avg('water_consumption_mld'),
    ).order_by('city')
    
    cities = [d['city'] for d in city_data]
    supply = [round(d['avg_supply'], 2) for d in city_data]
    consumption = [round(d['avg_consumption'], 2) for d in city_data]
    
    if return_data:
        return {
            'cities': cities,
            'supply': supply,
            'consumption': consumption,
        }
    
    fig = go.Figure(data=[
        go.Bar(name='Supply (MLD)', x=cities, y=supply, marker_color='#3498db'),
        go.Bar(name='Consumption (MLD)', x=cities, y=consumption, marker_color='#e74c3c'),
    ])
    
    fig.update_layout(
        title='Average Water Supply vs Consumption by City',
        xaxis_title='City',
        yaxis_title='Million Liters per Day (MLD)',
        barmode='group',
        template='plotly_white',
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
        height=400,
    )
    
    return fig.to_json()


def create_trend_line_chart(queryset, group_by='month', title=None, return_data=False):
    """
    Create a line chart showing trends over time.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        group_by: Grouping period ('month', 'year', 'day')
        title: Chart title
        return_data: If True, return raw data
        
    Returns:
        str: Plotly chart JSON or dict of raw data
    """
    df = export_to_dataframe(queryset)
    
    if len(df) == 0:
        return create_empty_chart("No data available for trend analysis")
    
    if group_by == 'month':
        df['period'] = df['date'].dt.to_period('M').astype(str)
    elif group_by == 'year':
        df['period'] = df['date'].dt.year.astype(str)
    else:
        df['period'] = df['date'].astype(str)
    
    trend_data = df.groupby('period').agg({
        'water_supply_mld': 'mean',
        'water_consumption_mld': 'mean',
        'shortage_percentage': 'mean',
    }).round(2).reset_index()
    
    if return_data:
        return trend_data.to_dict('records')
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=trend_data['period'],
        y=trend_data['water_supply_mld'],
        name='Supply',
        mode='lines+markers',
        line=dict(color='#3498db', width=2),
    ))
    
    fig.add_trace(go.Scatter(
        x=trend_data['period'],
        y=trend_data['water_consumption_mld'],
        name='Consumption',
        mode='lines+markers',
        line=dict(color='#e74c3c', width=2),
    ))
    
    fig.update_layout(
        title=title or 'Water Supply and Consumption Trends',
        xaxis_title='Period',
        yaxis_title='Million Liters per Day (MLD)',
        template='plotly_white',
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
        height=400,
        hovermode='x unified',
    )
    
    return fig.to_json()


def create_correlation_heatmap(correlation_matrix):
    """
    Create a heatmap visualization of correlation matrix.
    
    Args:
        correlation_matrix: Dictionary or DataFrame of correlations
        
    Returns:
        str: Plotly chart JSON
    """
    if isinstance(correlation_matrix, dict):
        columns = list(correlation_matrix.keys())
        values = [[correlation_matrix[col][idx] for col in columns] for idx in columns]
    else:
        columns = correlation_matrix.columns.tolist()
        values = correlation_matrix.values.tolist()
    
    # Format column names for display
    display_names = [name.replace('_', ' ').title() for name in columns]
    
    fig = go.Figure(data=go.Heatmap(
        z=values,
        x=display_names,
        y=display_names,
        colorscale='RdBu_r',
        zmid=0,
        text=[[f'{val:.2f}' for val in row] for row in values],
        texttemplate='%{text}',
        textfont=dict(size=10),
        hoverongaps=False,
    ))
    
    fig.update_layout(
        title='Correlation Matrix of Water Metrics',
        template='plotly_white',
        height=500,
        xaxis=dict(tickangle=45),
    )
    
    return fig.to_json()


def create_scarcity_cluster_chart(scarcity_results):
    """
    Create a scatter plot showing scarcity zone clusters.
    
    Args:
        scarcity_results: Results from detect_scarcity_zones function
        
    Returns:
        str: Plotly chart JSON
    """
    cluster_data = scarcity_results.get('cluster_data', {})
    
    if not cluster_data or 'traces' not in cluster_data:
        return create_empty_chart("Insufficient data for clustering visualization")
    
    fig = go.Figure()
    
    color_map = {
        'High Scarcity': '#e74c3c',
        'Medium Scarcity': '#f39c12',
        'Low Scarcity': '#27ae60',
    }
    
    for trace in cluster_data['traces']:
        fig.add_trace(go.Scatter(
            x=trace['x'],
            y=trace['y'],
            mode='markers',
            name=trace['name'],
            text=trace['text'],
            marker=dict(
                size=10,
                color=color_map.get(trace['name'], 'gray'),
                opacity=0.7,
            ),
            hovertemplate='%{text}<br>' + 
                          f"{cluster_data['x_label']}: " + '%{x:.2f}<br>' +
                          f"{cluster_data['y_label']}: " + '%{y:.2f}<extra></extra>',
        ))
    
    fig.update_layout(
        title='Water Scarcity Zone Clusters',
        xaxis_title=cluster_data.get('x_label', 'Feature 1'),
        yaxis_title=cluster_data.get('y_label', 'Feature 2'),
        template='plotly_white',
        height=500,
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
    )
    
    return fig.to_json()


def create_monthly_heatmap(queryset):
    """
    Create a heatmap showing monthly patterns across years.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        
    Returns:
        str: Plotly chart JSON
    """
    df = export_to_dataframe(queryset)
    
    if len(df) == 0:
        return create_empty_chart("No data available for heatmap")
    
    # Pivot data for heatmap
    pivot_data = df.pivot_table(
        values='shortage_percentage',
        index='year',
        columns='month',
        aggfunc='mean'
    ).round(2)
    
    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                   'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    
    # Ensure all months are present
    for month in range(1, 13):
        if month not in pivot_data.columns:
            pivot_data[month] = np.nan
    pivot_data = pivot_data.reindex(columns=range(1, 13))
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_data.values,
        x=month_names,
        y=[str(y) for y in pivot_data.index],
        colorscale='YlOrRd',
        text=[[f'{val:.1f}%' if not pd.isna(val) else '' for val in row] 
              for row in pivot_data.values],
        texttemplate='%{text}',
        hoverongaps=False,
        colorbar=dict(title='Shortage %'),
    ))
    
    fig.update_layout(
        title='Monthly Shortage Percentage by Year',
        xaxis_title='Month',
        yaxis_title='Year',
        template='plotly_white',
        height=400,
    )
    
    return fig.to_json()


def create_pie_chart(data=None, queryset=None, group_by=None, value_col=None, title=None):
    """
    Create a pie chart for distribution visualization.
    
    Args:
        data: Dictionary of {label: value} or DataFrame
        queryset: Django QuerySet (alternative to data)
        group_by: Column to group by (if using queryset)
        value_col: Column to sum/count (if using queryset)
        title: Chart title
        
    Returns:
        str: Plotly chart JSON
    """
    if data is not None:
        if isinstance(data, dict):
            labels = list(data.keys())
            values = list(data.values())
        else:
            return create_empty_chart("Invalid data format for pie chart")
    elif queryset is not None and group_by and value_col:
        aggregated = queryset.values(group_by).annotate(
            total=Sum(value_col)
        ).order_by('-total')
        labels = [d[group_by] for d in aggregated]
        values = [round(d['total'], 2) for d in aggregated]
    else:
        return create_empty_chart("Insufficient data for pie chart")
    
    colors = px.colors.qualitative.Set3[:len(labels)]
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.4,
        marker=dict(colors=colors),
        textposition='outside',
        textinfo='label+percent',
    )])
    
    fig.update_layout(
        title=title or 'Distribution',
        template='plotly_white',
        height=400,
        showlegend=True,
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=-0.2,
            xanchor='center',
            x=0.5
        ),
    )
    
    return fig.to_json()


def create_city_comparison_chart(comparison_data, cities, metrics):
    """
    Create grouped bar chart for city comparison.
    
    Args:
        comparison_data: Results from compare_cities function
        cities: List of city names
        metrics: List of metrics to compare
        
    Returns:
        dict: Dictionary of chart JSONs for each metric
    """
    charts = {}
    
    if not comparison_data or 'cities' not in comparison_data:
        return {'error': create_empty_chart("No comparison data available")}
    
    city_data = comparison_data['cities']
    
    # Create main comparison bar chart
    fig = go.Figure()
    
    colors = px.colors.qualitative.Set2[:len(metrics)]
    
    for i, metric in enumerate(metrics):
        values = []
        for city in cities:
            if city in city_data and metric in city_data[city]:
                values.append(city_data[city][metric]['average'])
            else:
                values.append(0)
        
        metric_display = metric.replace('_', ' ').title()
        fig.add_trace(go.Bar(
            name=metric_display,
            x=cities,
            y=values,
            marker_color=colors[i % len(colors)],
        ))
    
    fig.update_layout(
        title='City Comparison Across Metrics',
        xaxis_title='City',
        yaxis_title='Value',
        barmode='group',
        template='plotly_white',
        height=450,
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
    )
    
    charts['comparison'] = fig.to_json()
    
    # Create radar chart for multi-dimensional comparison
    if len(metrics) >= 3 and len(cities) <= 5:
        radar_fig = go.Figure()
        
        # Normalize values for radar chart
        for city in cities:
            if city in city_data:
                values = []
                for metric in metrics:
                    if metric in city_data[city]:
                        values.append(city_data[city][metric]['average'])
                    else:
                        values.append(0)
                
                # Close the polygon
                values.append(values[0])
                metric_names = [m.replace('_', ' ').title() for m in metrics]
                metric_names.append(metric_names[0])
                
                radar_fig.add_trace(go.Scatterpolar(
                    r=values,
                    theta=metric_names,
                    fill='toself',
                    name=city,
                ))
        
        radar_fig.update_layout(
            title='Multi-dimensional City Comparison',
            polar=dict(
                radialaxis=dict(visible=True, range=[0, None]),
            ),
            showlegend=True,
            template='plotly_white',
            height=450,
        )
        
        charts['radar'] = radar_fig.to_json()
    
    # Create efficiency ranking chart
    if 'rankings' in comparison_data:
        rankings = comparison_data['rankings']
        efficiency_scores = {
            city: city_data[city].get('efficiency_score', 0)
            for city in cities if city in city_data
        }
        
        sorted_cities = sorted(efficiency_scores.items(), key=lambda x: x[1], reverse=True)
        
        ranking_fig = go.Figure(data=[
            go.Bar(
                x=[c[0] for c in sorted_cities],
                y=[c[1] for c in sorted_cities],
                marker_color=['#27ae60' if c[1] >= 70 else '#f39c12' if c[1] >= 50 else '#e74c3c' 
                              for c in sorted_cities],
                text=[f'{c[1]:.1f}%' for c in sorted_cities],
                textposition='outside',
            )
        ])
        
        ranking_fig.update_layout(
            title='City Efficiency Scores',
            xaxis_title='City',
            yaxis_title='Efficiency Score (%)',
            template='plotly_white',
            height=400,
            yaxis=dict(range=[0, 100]),
        )
        
        charts['efficiency'] = ranking_fig.to_json()
    
    return charts


def create_empty_chart(message):
    """
    Create a placeholder chart with a message.
    
    Args:
        message: Message to display
        
    Returns:
        str: Plotly chart JSON
    """
    fig = go.Figure()
    
    fig.add_annotation(
        text=message,
        xref='paper',
        yref='paper',
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=16, color='gray'),
    )
    
    fig.update_layout(
        template='plotly_white',
        height=300,
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    
    return fig.to_json()
