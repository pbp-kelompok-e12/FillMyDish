from rest_framework import serializers
from .models import SavedRecipe


class SavedRecipeSerializer(serializers.ModelSerializer):

    steps = serializers.SerializerMethodField()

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
        ]

        read_only_fields = [
            "id",
            "name",
            "description",
            "image_url",
            "steps",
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