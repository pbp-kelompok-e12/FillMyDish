"""
URL configuration for FillMyDish project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Class-based views
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from django.conf import settings
from django.conf.urls.static import static
from FillMyDish import views
from FillMyDish.api_auth import (
    api_google_auth,
    api_logout,
    api_obtain_token,
    api_register,
)
from FillMyDish.api_profile import api_profile_page
from saved_recipe.api_views import (
    SavedRecipeListAPIView,
    SavedRecipeDetailAPIView,
)
from mealplan.api_views import MealPlanViewSet
from review.api_views import ReviewDetailAPIView, ReviewListAPIView
from moderation.api_views import BanAwareObtainAuthToken

# urls.py -> mendefinisikan URL routing untuk aplikasi FillMyDish, menghubungkan URL dengan 
#            tampilan (views)

api_router = DefaultRouter()
api_router.register("meal-plans", MealPlanViewSet, basename="api_meal_plan")

urlpatterns = [
    path("admin/", admin.site.urls),

    path("profile/", views.profile_view, name="profile"),
    path("profile/<str:username>/", views.user_profile_view, name="user_profile"),
    path("edit-profile/", views.edit_profile_view, name="edit_profile"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("accounts/google/login/", views.google_login_view, name="google_login"),
    path("accounts/google/callback/", views.google_callback_view, name="google_callback"),
    path("logout/", views.logout_view, name="logout"),
    path("api/auth/register/", api_register, name="api_register"),
    path("api/auth/google/", api_google_auth, name="api_google_auth"),
    path("api/auth/token/", api_obtain_token, name="api_token_auth"),
    path("api/auth/logout/", api_logout, name="api_logout"),
    path("api/profile-page/", api_profile_page, name="api_profile_page"),

    path("", include("recipefinder.urls")),
    path("", include("main.urls")),
    path("review/", include("review.urls")),
    path("", include("mealplan.urls")),
    path("saved-recipes/", include("saved_recipe.urls")),
    path("", include("moderation.urls")),
    path("api/saved-recipes/<int:pk>/",SavedRecipeDetailAPIView.as_view(),name="api_saved_recipe_detail"),
    path("api/saved-recipes/",SavedRecipeListAPIView.as_view(),name="api_saved_recipe_list"),
    path("api/", include(api_router.urls)),
    path("api/review/", ReviewListAPIView.as_view(), name="api_review_list"),
    path("api/review/<int:pk>/", ReviewDetailAPIView.as_view(), name="api_review_detail"),
    path("api/auth/token/", BanAwareObtainAuthToken.as_view(), name="api_token_auth"),
    path("api/auth/logout/", views.api_logout, name="api_logout"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


