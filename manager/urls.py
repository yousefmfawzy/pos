from django.urls import path
from . import views

urlpatterns = [
    path('categories/', views.TenantCategoryListCreateView.as_view(), name='category-list-create'),
    path('categories/<int:pk>/', views.TenantCategoryDetailView.as_view(), name='category-detail'),
    
    path('subcategories/', views.TenantSubcategoryListCreateView.as_view(), name='subcategory-list-create'),
    path('subcategories/<int:pk>/', views.TenantSubcategoryDetailView.as_view(), name='subcategory-detail'),

    path('business-categories/', views.BusinessCategoryListView.as_view(), name='business-category-list'),
]