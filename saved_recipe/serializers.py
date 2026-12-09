from rest_framework import serializers
from .models import SavedRecipe
from recipefinder.serializers import RecipeDetailSerializer


class SavedRecipeSerializer(serializers.ModelSerializer):

    steps = serializers.SerializerMethodField()
    detail = serializers.SerializerMethodField()

    class Meta:
        model = SavedRecipe

        fields = [
            "id",
            "name",
            "description",
            "image_url",
            "meal_category",
            "is_favorite",
            "steps",
            "detail",
        ]

        read_only_fields = [
            "id",
            "name",
            "description",
            "image_url",
            "steps",
            "detail",
        ]

    def get_steps(self, obj):
        if not obj.source_recipe:
            return []

        instructions = obj.source_recipe.instructions

        if not isinstance(instructions, list):
            return []

        steps = []

        for section in instructions:
            if isinstance(section, dict):
                steps.extend(section.get("steps") or [])

        return steps

    def get_detail(self, obj):
        if not obj.source_recipe:
            return None

        return RecipeDetailSerializer(
            obj.source_recipe,
            context=self.context
        ).data