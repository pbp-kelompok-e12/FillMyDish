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
class SavedRecipeListAPIView(ListAPIView):
    serializer_class = SavedRecipeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedRecipe.objects.filter(
            user=self.request.user
        ).order_by("-created_at")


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