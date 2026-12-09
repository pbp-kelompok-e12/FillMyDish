from rest_framework.generics import ListCreateAPIView
from django.shortcuts import get_object_or_404
from django.utils.html import strip_tags
from recipefinder.models import Recipe
from rest_framework.generics import (
    ListAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import SavedRecipe
from .serializers import SavedRecipeSerializer


# Mengambil daftar resep
class SavedRecipeListAPIView(ListCreateAPIView):
    serializer_class = SavedRecipeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedRecipe.objects.filter(
            user=self.request.user
        ).order_by("-created_at")

    def create(self, request, *args, **kwargs):
        recipe_id = request.data.get("recipe_id")

        try:
            recipe_id = int(recipe_id)
        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid recipe ID"},
                status=status.HTTP_400_BAD_REQUEST
            )

        source = get_object_or_404(
            Recipe,
            pk=recipe_id
        )

        recipe, created = SavedRecipe.objects.get_or_create(
            user=request.user,
            source_recipe=source,
            defaults={
                "name": source.title[:200],
                "description": strip_tags(
                    source.summary or ""
                ),
                "image_url": source.image or "",
            }
        )

        serializer = self.get_serializer(recipe)

        return Response(
            serializer.data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            )
        )

# Mengambil detail, update, dan delete resep
class SavedRecipeDetailAPIView(RetrieveUpdateDestroyAPIView):
    serializer_class = SavedRecipeSerializer
    permission_classes = [IsAuthenticated]

    http_method_names = [
        "get", "patch", "delete", "head", "options"
    ]

    def get_queryset(self):
        return SavedRecipe.objects.filter(
            user=self.request.user
        )

    def destroy(self, request, *args, **kwargs):
        recipe = self.get_object()

        if recipe.meal_plan_items.exists():
            return Response(
                {
                    "error": "Recipe is used in a meal plan."
                },
                status=status.HTTP_409_CONFLICT
            )

        self.perform_destroy(recipe)

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )