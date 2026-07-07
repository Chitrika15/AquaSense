"""
Views for the Urban Water Scarcity and Consumption Analysis System.

This module contains all view functions that handle HTTP requests,
process data, and render templates for the water analysis dashboard.
"""

import json
import logging
from datetime import datetime, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse, FileResponse
from django.db.models import Avg, Sum, Min, Max, Count
from django.db.models.functions import TruncMonth, ExtractYear, ExtractMonth
from django.utils import timezone
from django.core.paginator import Paginator

from .models import Dataset, WaterData, Report, Insight, AnalysisResult
from .forms import (
    DatasetUploadForm, 
    DashboardFilterForm, 
    ReportGenerationForm,
    CityComparisonForm
)
from .utils.data_processor import process_uploaded_file
from .utils.analytics import (
    calculate_statistics,
    calculate_correlations,
    analyze_seasonal_trends,
    detect_scarcity_zones,
    compare_cities
)
from .utils.visualizations import (
    create_supply_demand_chart,
    create_trend_line_chart,
    create_correlation_heatmap,
    create_scarcity_cluster_chart,
    create_city_comparison_chart,
    create_monthly_heatmap,
    create_pie_chart
)
from .utils.report_generator import generate_pdf_report, generate_excel_report

logger = logging.getLogger(__name__)


def home(request):
    """
    Render the home page with summary statistics and quick links.
    """
    # Get summary statistics for the home page
    total_records = WaterData.objects.count()
    total_cities = WaterData.objects.values('city').distinct().count()
    total_datasets = Dataset.objects.filter(status='completed').count()
    
    # Get latest data date
    latest_record = WaterData.objects.order_by('-date').first()
    latest_date = latest_record.date if latest_record else None
    
    # Calculate overall statistics
    if total_records > 0:
        stats = WaterData.objects.aggregate(
            avg_supply=Avg('water_supply_mld'),
            avg_consumption=Avg('water_consumption_mld'),
            avg_shortage=Avg('shortage_percentage'),
        )
    else:
        stats = {'avg_supply': 0, 'avg_consumption': 0, 'avg_shortage': 0}
    
    context = {
        'total_records': total_records,
        'total_cities': total_cities,
        'total_datasets': total_datasets,
        'latest_date': latest_date,
        'avg_supply': round(stats['avg_supply'] or 0, 2),
        'avg_consumption': round(stats['avg_consumption'] or 0, 2),
        'avg_shortage': round(stats['avg_shortage'] or 0, 2),
    }
    
    return render(request, 'water_analysis/home.html', context)


@login_required
def upload_dataset(request):
    """
    Handle dataset file upload and processing.
    
    Accepts CSV and Excel files, validates the schema, and stores
    records in the database.
    """
    if request.method == 'POST':
        form = DatasetUploadForm(request.POST, request.FILES)
        if form.is_valid():
            dataset = form.save(commit=False)
            dataset.uploaded_by = request.user
            dataset.status = 'processing'
            dataset.save()
            
            try:
                # Process the uploaded file
                result = process_uploaded_file(dataset)
                
                if result['success']:
                    dataset.status = 'completed'
                    dataset.record_count = result['record_count']
                    dataset.cities_covered = result['cities']
                    dataset.date_range_start = result['date_range'][0]
                    dataset.date_range_end = result['date_range'][1]
                    dataset.save()
                    
                    messages.success(
                        request,
                        f"Successfully uploaded {result['record_count']} records from {len(result['cities'])} cities."
                    )
                    return redirect('dashboard')
                else:
                    dataset.status = 'failed'
                    dataset.error_message = result['error']
                    dataset.save()
                    messages.error(request, f"Failed to process file: {result['error']}")
                    
            except Exception as e:
                logger.exception("Error processing uploaded file")
                dataset.status = 'failed'
                dataset.error_message = str(e)
                dataset.save()
                messages.error(request, f"Error processing file: {str(e)}")
    else:
        form = DatasetUploadForm()
    
    # Show recent uploads
    recent_datasets = Dataset.objects.filter(
        uploaded_by=request.user
    ).order_by('-uploaded_at')[:5]
    
    context = {
        'form': form,
        'recent_datasets': recent_datasets,
    }
    
    return render(request, 'water_analysis/upload.html', context)


@login_required
def dataset_list(request):
    """
    Display list of all uploaded datasets with management options.
    """
    datasets = Dataset.objects.all().order_by('-uploaded_at')
    paginator = Paginator(datasets, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    
    return render(request, 'water_analysis/dataset_list.html', context)


@login_required
def delete_dataset(request, dataset_id):
    """
    Delete a dataset and all associated water records.
    """
    dataset = get_object_or_404(Dataset, id=dataset_id)
    
    if request.method == 'POST':
        # Delete associated water records
        WaterData.objects.filter(dataset=dataset).delete()
        # Delete the dataset file
        if dataset.file:
            dataset.file.delete()
        dataset.delete()
        messages.success(request, f"Dataset '{dataset.name}' deleted successfully.")
        return redirect('dataset_list')
    
    return render(request, 'water_analysis/confirm_delete.html', {'dataset': dataset})


def dashboard(request):
    """
    Main dashboard view with interactive filters and summary visualizations.
    """
    form = DashboardFilterForm(request.GET or None)
    
    # Build query based on filters
    queryset = WaterData.objects.all()
    
    if form.is_valid():
        if form.cleaned_data.get('city'):
            queryset = queryset.filter(city=form.cleaned_data['city'])
        if form.cleaned_data.get('region'):
            queryset = queryset.filter(region=form.cleaned_data['region'])
        if form.cleaned_data.get('year'):
            queryset = queryset.filter(date__year=form.cleaned_data['year'])
        if form.cleaned_data.get('month'):
            queryset = queryset.filter(date__month=form.cleaned_data['month'])
    
    # Calculate summary statistics
    stats = calculate_statistics(queryset)
    
    # Generate visualizations
    supply_demand_chart = create_supply_demand_chart(queryset)
    trend_chart = create_trend_line_chart(queryset)
    regional_pie_chart = create_pie_chart(queryset, 'region', 'water_consumption_mld')
    
    # Get recent insights
    recent_insights = Insight.objects.filter(is_active=True)[:5]
    
    context = {
        'form': form,
        'stats': stats,
        'supply_demand_chart': supply_demand_chart,
        'trend_chart': trend_chart,
        'regional_pie_chart': regional_pie_chart,
        'recent_insights': recent_insights,
        'total_records': queryset.count(),
    }
    
    return render(request, 'water_analysis/dashboard.html', context)


def seasonal_trends(request):
    """
    Seasonal trend analysis page showing monthly patterns across years.
    """
    form = DashboardFilterForm(request.GET or None)
    
    queryset = WaterData.objects.all()
    if form.is_valid():
        if form.cleaned_data.get('city'):
            queryset = queryset.filter(city=form.cleaned_data['city'])
    
    # Analyze seasonal trends
    trend_data = analyze_seasonal_trends(queryset)
    
    # Generate visualizations
    monthly_trend_chart = create_trend_line_chart(
        queryset, 
        group_by='month',
        title='Monthly Supply and Consumption Trends'
    )
    monthly_heatmap = create_monthly_heatmap(queryset)
    
    # Identify peak months
    peak_consumption = trend_data.get('peak_consumption_month')
    peak_shortage = trend_data.get('peak_shortage_month')
    
    context = {
        'form': form,
        'trend_data': trend_data,
        'monthly_trend_chart': monthly_trend_chart,
        'monthly_heatmap': monthly_heatmap,
        'peak_consumption': peak_consumption,
        'peak_shortage': peak_shortage,
    }
    
    return render(request, 'water_analysis/seasonal_trends.html', context)


def correlation_analysis(request):
    """
    Correlation analysis page showing relationships between variables.
    """
    form = DashboardFilterForm(request.GET or None)
    
    queryset = WaterData.objects.all()
    if form.is_valid():
        if form.cleaned_data.get('city'):
            queryset = queryset.filter(city=form.cleaned_data['city'])
    
    # Calculate correlations
    correlation_data = calculate_correlations(queryset)
    
    # Generate correlation heatmap
    correlation_heatmap = create_correlation_heatmap(correlation_data['matrix'])
    
    # Extract key insights from correlations
    key_correlations = correlation_data.get('key_insights', [])
    
    context = {
        'form': form,
        'correlation_data': correlation_data,
        'correlation_heatmap': correlation_heatmap,
        'key_correlations': key_correlations,
    }
    
    return render(request, 'water_analysis/correlation.html', context)


def scarcity_detection(request):
    """
    Water scarcity detection page using ML clustering.
    """
    form = DashboardFilterForm(request.GET or None)
    
    queryset = WaterData.objects.all()
    if form.is_valid():
        if form.cleaned_data.get('city'):
            queryset = queryset.filter(city=form.cleaned_data['city'])
        if form.cleaned_data.get('year'):
            queryset = queryset.filter(date__year=form.cleaned_data['year'])
    
    # Perform scarcity zone clustering
    scarcity_results = detect_scarcity_zones(queryset)
    
    # Generate visualizations
    cluster_chart = create_scarcity_cluster_chart(scarcity_results)
    scarcity_distribution = create_pie_chart(
        data=scarcity_results.get('zone_distribution', {}),
        title='Scarcity Zone Distribution'
    )
    
    # Get high-scarcity regions
    high_scarcity_zones = scarcity_results.get('high_scarcity_zones', [])
    
    context = {
        'form': form,
        'scarcity_results': scarcity_results,
        'cluster_chart': cluster_chart,
        'scarcity_distribution': scarcity_distribution,
        'high_scarcity_zones': high_scarcity_zones,
    }
    
    return render(request, 'water_analysis/scarcity_detection.html', context)


def city_comparison(request):
    """
    City comparison page for benchmarking across cities.
    """
    form = CityComparisonForm(request.GET or None)
    
    comparison_data = None
    comparison_charts = {}
    
    if form.is_valid() and form.cleaned_data.get('cities'):
        selected_cities = form.cleaned_data['cities']
        selected_metrics = form.cleaned_data['metrics']
        
        # Perform comparison analysis
        comparison_data = compare_cities(selected_cities, selected_metrics)
        
        # Generate comparison charts
        comparison_charts = create_city_comparison_chart(
            comparison_data,
            selected_cities,
            selected_metrics
        )
    
    context = {
        'form': form,
        'comparison_data': comparison_data,
        'comparison_charts': comparison_charts,
    }
    
    return render(request, 'water_analysis/city_comparison.html', context)


@login_required
def reports(request):
    """
    Report generation and management page.
    """
    form = ReportGenerationForm()
    
    # Get previously generated reports
    user_reports = Report.objects.filter(
        generated_by=request.user
    ).order_by('-generated_at')[:10]
    
    context = {
        'form': form,
        'reports': user_reports,
    }
    
    return render(request, 'water_analysis/reports.html', context)


@login_required
def generate_report(request):
    """
    Generate a new report based on user parameters.
    """
    if request.method != 'POST':
        return redirect('reports')
    
    form = ReportGenerationForm(request.POST)
    
    if form.is_valid():
        try:
            # Build query based on parameters
            queryset = WaterData.objects.all()
            
            cities = form.cleaned_data.get('cities')
            if cities:
                queryset = queryset.filter(city__in=cities)
            
            start_date = form.cleaned_data.get('start_date')
            end_date = form.cleaned_data.get('end_date')
            if start_date:
                queryset = queryset.filter(date__gte=start_date)
            if end_date:
                queryset = queryset.filter(date__lte=end_date)
            
            # Generate report
            report_type = form.cleaned_data['report_type']
            report_format = form.cleaned_data['format']
            include_charts = form.cleaned_data.get('include_charts', True)
            include_recommendations = form.cleaned_data.get('include_recommendations', True)
            
            # Create report record
            report = Report.objects.create(
                title=f"{report_type.title()} Report - {datetime.now().strftime('%Y-%m-%d')}",
                report_type=report_type,
                format=report_format,
                parameters={
                    'cities': cities,
                    'start_date': str(start_date) if start_date else None,
                    'end_date': str(end_date) if end_date else None,
                    'include_charts': include_charts,
                    'include_recommendations': include_recommendations,
                },
                generated_by=request.user,
            )
            
            # Generate the actual report file
            if report_format == 'pdf':
                file_path = generate_pdf_report(
                    queryset, 
                    report_type,
                    include_charts,
                    include_recommendations
                )
            else:
                file_path = generate_excel_report(queryset, report_type)
            
            report.file = file_path
            report.save()
            
            messages.success(request, "Report generated successfully!")
            return redirect('download_report', report_id=report.id)
            
        except Exception as e:
            logger.exception("Error generating report")
            messages.error(request, f"Error generating report: {str(e)}")
    
    return redirect('reports')


@login_required
def download_report(request, report_id):
    """
    Download a generated report file.
    """
    report = get_object_or_404(Report, id=report_id)
    
    if report.file:
        report.download_count += 1
        report.save()
        return FileResponse(
            report.file.open('rb'),
            as_attachment=True,
            filename=f"{report.title}.{report.format}"
        )
    
    messages.error(request, "Report file not found.")
    return redirect('reports')


def insights(request):
    """
    Display data-driven insights and conservation recommendations.
    """
    # Get active insights ordered by priority
    all_insights = Insight.objects.filter(is_active=True)
    
    # Group by category
    insights_by_category = {}
    for insight in all_insights:
        category = insight.get_category_display()
        if category not in insights_by_category:
            insights_by_category[category] = []
        insights_by_category[category].append(insight)
    
    # Generate general conservation recommendations
    conservation_tips = [
        {
            'title': 'Rainwater Harvesting',
            'description': 'Implement rooftop rainwater collection systems in residential and commercial buildings.',
            'impact': 'Can reduce municipal water demand by 20-30%',
        },
        {
            'title': 'Smart Metering',
            'description': 'Install smart water meters for real-time consumption monitoring and leak detection.',
            'impact': 'Reduces wastage by 15-20%',
        },
        {
            'title': 'Greywater Recycling',
            'description': 'Treat and reuse greywater from bathrooms and kitchens for non-potable purposes.',
            'impact': 'Saves up to 40% of household water consumption',
        },
        {
            'title': 'Drip Irrigation',
            'description': 'Replace flood irrigation with drip systems in parks and agricultural areas.',
            'impact': 'Reduces agricultural water use by 30-50%',
        },
        {
            'title': 'Public Awareness Campaigns',
            'description': 'Conduct community programs on water conservation practices and responsible usage.',
            'impact': 'Behavioral change can reduce demand by 10-15%',
        },
    ]
    
    context = {
        'insights_by_category': insights_by_category,
        'conservation_tips': conservation_tips,
        'total_insights': all_insights.count(),
    }
    
    return render(request, 'water_analysis/insights.html', context)


# API Views for AJAX requests

def api_dashboard_data(request):
    """
    API endpoint for fetching dashboard data via AJAX.
    """
    city = request.GET.get('city')
    region = request.GET.get('region')
    year = request.GET.get('year')
    month = request.GET.get('month')
    
    queryset = WaterData.objects.all()
    
    if city:
        queryset = queryset.filter(city=city)
    if region:
        queryset = queryset.filter(region=region)
    if year:
        queryset = queryset.filter(date__year=year)
    if month:
        queryset = queryset.filter(date__month=month)
    
    stats = calculate_statistics(queryset)
    
    return JsonResponse({
        'success': True,
        'stats': stats,
        'record_count': queryset.count(),
    })


def api_chart_data(request, chart_type):
    """
    API endpoint for fetching specific chart data.
    """
    city = request.GET.get('city')
    year = request.GET.get('year')
    
    queryset = WaterData.objects.all()
    
    if city:
        queryset = queryset.filter(city=city)
    if year:
        queryset = queryset.filter(date__year=year)
    
    if chart_type == 'supply_demand':
        chart_data = create_supply_demand_chart(queryset, return_data=True)
    elif chart_type == 'trend':
        chart_data = create_trend_line_chart(queryset, return_data=True)
    elif chart_type == 'correlation':
        corr_data = calculate_correlations(queryset)
        chart_data = corr_data['matrix']
    else:
        return JsonResponse({'success': False, 'error': 'Unknown chart type'})
    
    return JsonResponse({
        'success': True,
        'data': chart_data,
    })


def api_filter_options(request):
    """
    API endpoint for fetching filter options dynamically.
    """
    cities = list(WaterData.objects.values_list('city', flat=True).distinct())
    regions = list(WaterData.objects.values_list('region', flat=True).distinct())
    
    dates = WaterData.objects.values_list('date', flat=True).distinct()
    years = sorted(set(d.year for d in dates), reverse=True)
    
    return JsonResponse({
        'cities': sorted(set(cities)),
        'regions': sorted(set(regions)),
        'years': years,
    })
