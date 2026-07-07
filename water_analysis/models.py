"""
Database models for the Urban Water Scarcity and Consumption Analysis System.

These models define the structure for storing water data, uploaded datasets,
analysis results, and generated reports. Using Djongo, these Django models
are mapped to MongoDB collections.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid


class Dataset(models.Model):
    """
    Represents an uploaded dataset file containing water data.
    
    Tracks metadata about each upload including the source file,
    upload timestamp, record count, and processing status.
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pending Processing'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, help_text="Name of the dataset")
    description = models.TextField(blank=True, help_text="Optional description")
    file = models.FileField(upload_to='uploads/datasets/')
    uploaded_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='uploaded_datasets'
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    record_count = models.IntegerField(default=0)
    cities_covered = models.JSONField(default=list)  # List of city names
    date_range_start = models.DateField(null=True, blank=True)
    date_range_end = models.DateField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Dataset'
        verbose_name_plural = 'Datasets'
    
    def __str__(self):
        return f"{self.name} ({self.record_count} records)"


class WaterData(models.Model):
    """
    Individual water data record containing all metrics for a specific
    city, region, and date.
    
    This is the primary data model storing consumption, supply, and
    environmental metrics used for all analyses.
    """
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name='water_records',
        null=True
    )
    
    # Location identifiers
    city = models.CharField(max_length=100, db_index=True)
    region = models.CharField(max_length=100, db_index=True)
    
    # Temporal identifier
    date = models.DateField(db_index=True)
    
    # Water supply and consumption (Million Liters per Day)
    water_supply_mld = models.FloatField(
        help_text="Water supply in Million Liters per Day"
    )
    water_consumption_mld = models.FloatField(
        help_text="Water consumption in Million Liters per Day"
    )
    
    # Environmental factors
    rainfall_mm = models.FloatField(
        default=0,
        help_text="Rainfall in millimeters"
    )
    population_density = models.FloatField(
        help_text="Population per square kilometer"
    )
    groundwater_level = models.FloatField(
        help_text="Groundwater level in meters below ground"
    )
    reservoir_level = models.FloatField(
        help_text="Reservoir level as percentage of capacity"
    )
    
    # Derived metrics (can be calculated or provided)
    shortage_percentage = models.FloatField(
        default=0,
        help_text="Water shortage as percentage"
    )
    wastage_percentage = models.FloatField(
        default=0,
        help_text="Water wastage as percentage"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-date', 'city', 'region']
        verbose_name = 'Water Data Record'
        verbose_name_plural = 'Water Data Records'
        indexes = [
            models.Index(fields=['city', 'date']),
            models.Index(fields=['region', 'date']),
            models.Index(fields=['city', 'region', 'date']),
        ]
    
    def __str__(self):
        return f"{self.city} - {self.region} ({self.date})"
    
    @property
    def supply_demand_gap(self):
        """Calculate the gap between supply and consumption."""
        return self.water_supply_mld - self.water_consumption_mld
    
    @property
    def is_deficit(self):
        """Check if there's a supply deficit."""
        return self.water_consumption_mld > self.water_supply_mld


class AnalysisResult(models.Model):
    """
    Stores results of analyses performed on water data.
    
    This allows caching of computationally expensive analysis results
    for quick retrieval in the dashboard.
    """
    
    ANALYSIS_TYPES = [
        ('seasonal', 'Seasonal Trend Analysis'),
        ('correlation', 'Correlation Analysis'),
        ('clustering', 'Scarcity Clustering'),
        ('comparison', 'City Comparison'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis_type = models.CharField(max_length=50, choices=ANALYSIS_TYPES)
    parameters = models.JSONField(default=dict)  # Filters applied
    results = models.JSONField(default=dict)  # Analysis output
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()  # Cache expiration
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Analysis Result'
        verbose_name_plural = 'Analysis Results'
    
    def __str__(self):
        return f"{self.get_analysis_type_display()} - {self.created_at}"
    
    @property
    def is_expired(self):
        """Check if the cached result has expired."""
        return timezone.now() > self.expires_at


class Report(models.Model):
    """
    Generated reports that can be downloaded by users.
    """
    
    FORMAT_CHOICES = [
        ('pdf', 'PDF Document'),
        ('excel', 'Excel Spreadsheet'),
        ('csv', 'CSV File'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    report_type = models.CharField(max_length=50)  # e.g., 'full', 'summary', 'city'
    format = models.CharField(max_length=10, choices=FORMAT_CHOICES, default='pdf')
    parameters = models.JSONField(default=dict)  # Filters/options used
    file = models.FileField(upload_to='reports/', null=True, blank=True)
    generated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='generated_reports'
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    download_count = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['-generated_at']
        verbose_name = 'Report'
        verbose_name_plural = 'Reports'
    
    def __str__(self):
        return f"{self.title} ({self.format.upper()})"


class Insight(models.Model):
    """
    Data-driven insights and recommendations generated from analysis.
    """
    
    PRIORITY_CHOICES = [
        ('high', 'High Priority'),
        ('medium', 'Medium Priority'),
        ('low', 'Low Priority'),
    ]
    
    CATEGORY_CHOICES = [
        ('infrastructure', 'Infrastructure'),
        ('conservation', 'Conservation'),
        ('policy', 'Policy'),
        ('distribution', 'Distribution'),
        ('monitoring', 'Monitoring'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES)
    affected_cities = models.JSONField(default=list)
    affected_regions = models.JSONField(default=list)
    data_evidence = models.JSONField(default=dict)  # Supporting data points
    recommendation = models.TextField()
    estimated_impact = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-priority', '-created_at']
        verbose_name = 'Insight'
        verbose_name_plural = 'Insights'
    
    def __str__(self):
        return f"[{self.priority.upper()}] {self.title}"
