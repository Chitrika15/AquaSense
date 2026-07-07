"""
URL patterns for the Water Analysis application.

Maps URLs to view functions for all pages in the application including
the dashboard, analysis pages, and report generation.
"""

from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .forms import LoginForm

urlpatterns = [
    # Home and authentication
    path('', views.home, name='home'),
    path('login/', auth_views.LoginView.as_view(
        template_name='water_analysis/login.html',
        authentication_form=LoginForm
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # Dataset management
    path('upload/', views.upload_dataset, name='upload_dataset'),
    path('datasets/', views.dataset_list, name='dataset_list'),
    path('datasets/<uuid:dataset_id>/delete/', views.delete_dataset, name='delete_dataset'),
    
    # Main dashboard
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Analysis pages
    path('seasonal-trends/', views.seasonal_trends, name='seasonal_trends'),
    path('correlation/', views.correlation_analysis, name='correlation_analysis'),
    path('scarcity-detection/', views.scarcity_detection, name='scarcity_detection'),
    path('city-comparison/', views.city_comparison, name='city_comparison'),
    
    # Reports and insights
    path('reports/', views.reports, name='reports'),
    path('reports/generate/', views.generate_report, name='generate_report'),
    path('reports/<uuid:report_id>/download/', views.download_report, name='download_report'),
    path('insights/', views.insights, name='insights'),
    
    # API endpoints for AJAX requests
    path('api/dashboard-data/', views.api_dashboard_data, name='api_dashboard_data'),
    path('api/chart-data/<str:chart_type>/', views.api_chart_data, name='api_chart_data'),
    path('api/filter-options/', views.api_filter_options, name='api_filter_options'),
]
