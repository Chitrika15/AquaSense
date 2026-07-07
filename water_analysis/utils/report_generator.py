"""
Report generation utilities for PDF and Excel exports.

This module provides functions to generate downloadable reports
containing analysis results, visualizations, and recommendations.
"""

import os
from io import BytesIO
from datetime import datetime
import pandas as pd
from django.conf import settings

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
    PageBreak, Image
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

from .data_processor import export_to_dataframe
from .analytics import calculate_statistics, analyze_seasonal_trends


def generate_pdf_report(queryset, report_type, include_charts=True, include_recommendations=True):
    """
    Generate a PDF report from water data analysis.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        report_type: Type of report ('full', 'summary', 'seasonal', etc.)
        include_charts: Whether to include visualizations
        include_recommendations: Whether to include recommendations section
        
    Returns:
        str: Path to generated PDF file
    """
    # Create reports directory if it doesn't exist
    reports_dir = os.path.join(settings.MEDIA_ROOT, 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'water_analysis_report_{report_type}_{timestamp}.pdf'
    filepath = os.path.join(reports_dir, filename)
    
    # Create PDF document
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72
    )
    
    # Build content
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#2c3e50')
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=12,
        spaceBefore=20,
        textColor=colors.HexColor('#3498db')
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=10,
        alignment=TA_JUSTIFY
    )
    
    # Title
    story.append(Paragraph('Urban Water Scarcity Analysis Report', title_style))
    story.append(Paragraph(
        f'Generated on: {datetime.now().strftime("%B %d, %Y at %I:%M %p")}',
        ParagraphStyle('Date', parent=styles['Normal'], alignment=TA_CENTER)
    ))
    story.append(Spacer(1, 30))
    
    # Executive Summary
    story.append(Paragraph('Executive Summary', heading_style))
    
    stats = calculate_statistics(queryset)
    df = export_to_dataframe(queryset)
    
    summary_text = f"""
    This report analyzes water supply and consumption data covering 
    <b>{queryset.count()}</b> records across <b>{df['city'].nunique()}</b> cities 
    and <b>{df['region'].nunique()}</b> regions. The analysis period spans from 
    <b>{df['date'].min().strftime('%B %Y')}</b> to <b>{df['date'].max().strftime('%B %Y')}</b>.
    """
    story.append(Paragraph(summary_text, body_style))
    
    # Key Statistics Table
    story.append(Spacer(1, 20))
    story.append(Paragraph('Key Statistics', heading_style))
    
    stats_data = [
        ['Metric', 'Value'],
        ['Total Water Supply', f"{stats['total_supply']:,.2f} MLD"],
        ['Total Water Consumption', f"{stats['total_consumption']:,.2f} MLD"],
        ['Average Daily Supply', f"{stats['avg_supply']:,.2f} MLD"],
        ['Average Daily Consumption', f"{stats['avg_consumption']:,.2f} MLD"],
        ['Average Shortage', f"{stats['avg_shortage']:.2f}%"],
        ['Average Wastage', f"{stats['avg_wastage']:.2f}%"],
        ['Maximum Shortage Recorded', f"{stats['max_shortage']:.2f}%"],
        ['Supply-Demand Balance', f"{stats['supply_demand_balance']:.2f}%"],
    ]
    
    stats_table = Table(stats_data, colWidths=[3*inch, 2*inch])
    stats_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 1, colors.white),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 1), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 8),
    ]))
    story.append(stats_table)
    
    # City-wise Analysis
    story.append(PageBreak())
    story.append(Paragraph('City-wise Analysis', heading_style))
    
    city_stats = df.groupby('city').agg({
        'water_supply_mld': 'mean',
        'water_consumption_mld': 'mean',
        'shortage_percentage': 'mean',
        'wastage_percentage': 'mean',
    }).round(2)
    
    city_data = [['City', 'Avg Supply', 'Avg Consumption', 'Avg Shortage %', 'Avg Wastage %']]
    for city, row in city_stats.iterrows():
        city_data.append([
            city,
            f"{row['water_supply_mld']:.2f}",
            f"{row['water_consumption_mld']:.2f}",
            f"{row['shortage_percentage']:.2f}%",
            f"{row['wastage_percentage']:.2f}%",
        ])
    
    city_table = Table(city_data, colWidths=[1.5*inch, 1.2*inch, 1.5*inch, 1.2*inch, 1.2*inch])
    city_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27ae60')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
    ]))
    story.append(city_table)
    
    # Seasonal Analysis
    if report_type in ['full', 'seasonal']:
        story.append(Spacer(1, 30))
        story.append(Paragraph('Seasonal Trend Analysis', heading_style))
        
        seasonal = analyze_seasonal_trends(queryset)
        
        if 'seasonal_stats' in seasonal:
            seasonal_text = "The analysis reveals distinct seasonal patterns in water consumption:"
            story.append(Paragraph(seasonal_text, body_style))
            
            for season, data in seasonal['seasonal_stats'].items():
                season_para = f"""
                <b>{season.replace('_', ' ').title()}:</b> Average supply of {data['avg_supply']} MLD 
                with consumption of {data['avg_consumption']} MLD. 
                Shortage averages {data['avg_shortage']}% with {data['avg_rainfall']} mm rainfall.
                """
                story.append(Paragraph(season_para, body_style))
    
    # Recommendations
    if include_recommendations:
        story.append(PageBreak())
        story.append(Paragraph('Recommendations', heading_style))
        
        recommendations = generate_recommendations(stats, df)
        
        for i, rec in enumerate(recommendations, 1):
            rec_text = f"<b>{i}. {rec['title']}:</b> {rec['description']}"
            story.append(Paragraph(rec_text, body_style))
            story.append(Spacer(1, 5))
    
    # Build PDF
    doc.build(story)
    
    # Return relative path for database storage
    return f'reports/{filename}'


def generate_excel_report(queryset, report_type):
    """
    Generate an Excel report with multiple worksheets.
    
    Args:
        queryset: Django QuerySet of WaterData objects
        report_type: Type of report
        
    Returns:
        str: Path to generated Excel file
    """
    # Create reports directory
    reports_dir = os.path.join(settings.MEDIA_ROOT, 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'water_analysis_report_{report_type}_{timestamp}.xlsx'
    filepath = os.path.join(reports_dir, filename)
    
    df = export_to_dataframe(queryset)
    
    with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
        # Raw Data sheet
        df.to_excel(writer, sheet_name='Raw Data', index=False)
        
        # Summary Statistics sheet
        stats = calculate_statistics(queryset)
        stats_df = pd.DataFrame([stats]).T
        stats_df.columns = ['Value']
        stats_df.index.name = 'Metric'
        stats_df.to_excel(writer, sheet_name='Summary Statistics')
        
        # City-wise Analysis sheet
        city_analysis = df.groupby('city').agg({
            'water_supply_mld': ['mean', 'min', 'max', 'sum'],
            'water_consumption_mld': ['mean', 'min', 'max', 'sum'],
            'shortage_percentage': ['mean', 'max'],
            'wastage_percentage': ['mean', 'max'],
        }).round(2)
        city_analysis.to_excel(writer, sheet_name='City Analysis')
        
        # Monthly Analysis sheet
        monthly = df.groupby(['year', 'month']).agg({
            'water_supply_mld': 'mean',
            'water_consumption_mld': 'mean',
            'shortage_percentage': 'mean',
            'rainfall_mm': 'sum',
        }).round(2)
        monthly.to_excel(writer, sheet_name='Monthly Analysis')
        
        # Regional Analysis sheet
        regional = df.groupby('region').agg({
            'water_supply_mld': 'mean',
            'water_consumption_mld': 'mean',
            'shortage_percentage': 'mean',
            'groundwater_level': 'mean',
            'reservoir_level': 'mean',
        }).round(2)
        regional.to_excel(writer, sheet_name='Regional Analysis')
    
    return f'reports/{filename}'


def generate_recommendations(stats, df):
    """
    Generate data-driven recommendations based on analysis results.
    
    Args:
        stats: Statistics dictionary
        df: Analysis DataFrame
        
    Returns:
        list: List of recommendation dictionaries
    """
    recommendations = []
    
    # Check for high shortage
    if stats['avg_shortage'] > 15:
        recommendations.append({
            'title': 'Address Critical Water Shortage',
            'description': f"With an average shortage of {stats['avg_shortage']:.1f}%, immediate action is needed. "
                          "Consider emergency water supply arrangements, restricting non-essential usage, "
                          "and accelerating groundwater recharge projects.",
            'priority': 'high'
        })
    
    # Check for high wastage
    if stats['avg_wastage'] > 20:
        recommendations.append({
            'title': 'Reduce Water Wastage',
            'description': f"Current wastage rate of {stats['avg_wastage']:.1f}% indicates significant losses. "
                          "Prioritize pipeline maintenance, implement leak detection systems, "
                          "and conduct infrastructure audits.",
            'priority': 'high'
        })
    
    # Check supply-demand balance
    if stats['supply_demand_balance'] < 5:
        recommendations.append({
            'title': 'Increase Supply Capacity',
            'description': "Supply barely meets demand. Explore alternative water sources, "
                          "invest in desalination plants for coastal cities, "
                          "and implement interbasin water transfer schemes.",
            'priority': 'medium'
        })
    
    # Groundwater concerns
    if stats['avg_groundwater'] > 10:  # Deeper groundwater level indicates depletion
        recommendations.append({
            'title': 'Groundwater Conservation',
            'description': "Groundwater levels indicate potential depletion. "
                          "Implement mandatory rainwater harvesting, regulate borewell drilling, "
                          "and promote artificial recharge structures.",
            'priority': 'medium'
        })
    
    # Seasonal recommendations
    if 'month' in df.columns:
        summer_months = df[df['month'].isin([4, 5, 6])]
        if len(summer_months) > 0:
            summer_shortage = summer_months['shortage_percentage'].mean()
            if summer_shortage > 20:
                recommendations.append({
                    'title': 'Summer Preparedness Plan',
                    'description': f"Summer months show {summer_shortage:.1f}% average shortage. "
                                  "Implement water rationing schedules, increase tanker supplies, "
                                  "and launch public awareness campaigns before peak season.",
                    'priority': 'high'
                })
    
    # Regional disparity
    if 'region' in df.columns:
        regional_shortage = df.groupby('region')['shortage_percentage'].mean()
        if regional_shortage.max() - regional_shortage.min() > 15:
            recommendations.append({
                'title': 'Address Regional Disparity',
                'description': "Significant variation in water availability across regions. "
                              "Review distribution network, ensure equitable allocation, "
                              "and prioritize infrastructure investment in underserved areas.",
                'priority': 'medium'
            })
    
    # General recommendations
    recommendations.extend([
        {
            'title': 'Smart Water Management',
            'description': "Deploy IoT-based smart meters for real-time monitoring, "
                          "implement SCADA systems for automated distribution control, "
                          "and establish a central dashboard for decision-making.",
            'priority': 'medium'
        },
        {
            'title': 'Public Participation',
            'description': "Launch water conservation awareness programs, "
                          "introduce incentives for low consumption, "
                          "and establish community water user groups.",
            'priority': 'low'
        },
    ])
    
    return recommendations
