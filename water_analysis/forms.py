"""
Django forms for the Urban Water Analysis application.

These forms handle user input validation for dataset uploads,
filter controls, and report generation parameters.
"""

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import Dataset, WaterData


class LoginForm(AuthenticationForm):
    """
    Custom styled login form using Bootstrap classes.
    """
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username',
            'autofocus': True,
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
        })
    )


class DatasetUploadForm(forms.ModelForm):
    """
    Form for uploading new water data datasets.
    
    Validates file type and provides user-friendly field styling.
    """
    
    ALLOWED_EXTENSIONS = ['csv', 'xlsx', 'xls']
    
    class Meta:
        model = Dataset
        fields = ['name', 'description', 'file']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter dataset name',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Optional description of the dataset',
                'rows': 3,
            }),
            'file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.csv,.xlsx,.xls',
            }),
        }
    
    def clean_file(self):
        """Validate uploaded file type."""
        file = self.cleaned_data.get('file')
        if file:
            extension = file.name.split('.')[-1].lower()
            if extension not in self.ALLOWED_EXTENSIONS:
                raise forms.ValidationError(
                    f"Invalid file type. Allowed types: {', '.join(self.ALLOWED_EXTENSIONS)}"
                )
            # Check file size (max 10MB)
            if file.size > 10 * 1024 * 1024:
                raise forms.ValidationError("File size must be less than 10MB.")
        return file


class DashboardFilterForm(forms.Form):
    """
    Filter form for the main dashboard and analysis pages.
    
    Provides dynamic choices based on available data in the database.
    """
    
    city = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    region = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    year = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    month = forms.ChoiceField(
        required=False,
        choices=[('', 'All Months')] + [(i, i) for i in range(1, 13)],
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._populate_choices()
    
    def _populate_choices(self):
        """Dynamically populate choices from database."""
        # Get unique cities
        cities = WaterData.objects.values_list('city', flat=True).distinct()
        self.fields['city'].choices = [('', 'All Cities')] + [
            (c, c) for c in sorted(set(cities))
        ]
        
        # Get unique regions
        regions = WaterData.objects.values_list('region', flat=True).distinct()
        self.fields['region'].choices = [('', 'All Regions')] + [
            (r, r) for r in sorted(set(regions))
        ]
        
        # Get unique years
        dates = WaterData.objects.values_list('date', flat=True).distinct()
        years = sorted(set(d.year for d in dates), reverse=True)
        self.fields['year'].choices = [('', 'All Years')] + [
            (y, y) for y in years
        ]


class ReportGenerationForm(forms.Form):
    """
    Form for configuring report generation parameters.
    """
    
    REPORT_TYPES = [
        ('full', 'Full Analysis Report'),
        ('summary', 'Executive Summary'),
        ('seasonal', 'Seasonal Analysis Report'),
        ('city', 'City-specific Report'),
        ('scarcity', 'Scarcity Zone Report'),
    ]
    
    FORMAT_CHOICES = [
        ('pdf', 'PDF Document'),
        ('excel', 'Excel Spreadsheet'),
    ]
    
    report_type = forms.ChoiceField(
        choices=REPORT_TYPES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    format = forms.ChoiceField(
        choices=FORMAT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    cities = forms.MultipleChoiceField(
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'})
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    include_charts = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    include_recommendations = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Populate cities from database
        cities = WaterData.objects.values_list('city', flat=True).distinct()
        self.fields['cities'].choices = [(c, c) for c in sorted(set(cities))]
    
    def clean(self):
        """Validate date range if provided."""
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("Start date must be before end date.")
        
        return cleaned_data


class CityComparisonForm(forms.Form):
    """
    Form for selecting cities to compare.
    """
    
    cities = forms.MultipleChoiceField(
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'})
    )
    metrics = forms.MultipleChoiceField(
        choices=[
            ('water_supply_mld', 'Water Supply'),
            ('water_consumption_mld', 'Water Consumption'),
            ('shortage_percentage', 'Shortage %'),
            ('wastage_percentage', 'Wastage %'),
            ('groundwater_level', 'Groundwater Level'),
            ('reservoir_level', 'Reservoir Level'),
        ],
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        initial=['water_supply_mld', 'water_consumption_mld']
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cities = WaterData.objects.values_list('city', flat=True).distinct()
        self.fields['cities'].choices = [(c, c) for c in sorted(set(cities))]
