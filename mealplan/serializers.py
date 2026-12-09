from django.db import transaction
from rest_framework import serializers

from saved_recipe.models import SavedRecipe

from .models import MealPlan, MealPlanItem


class MealPlanRecipeSerializer(serializers.ModelSerializer):
    source_recipe_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = SavedRecipe
        fields = [
            "id",
            "name",
            "description",
            "image_url",
            "meal_category",
            "is_favorite",
            "source_recipe_id",
        ]


class MealPlanItemSerializer(serializers.ModelSerializer):
    recipe = MealPlanRecipeSerializer(read_only=True)

    class Meta:
        model = MealPlanItem
        fields = ["id", "order", "recipe"]


class MealPlanSerializer(serializers.ModelSerializer):
    items = MealPlanItemSerializer(many=True, read_only=True)
    recipe_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        write_only=True,
        required=False,
    )

    class Meta:
        model = MealPlan
        fields = ["id", "title", "description", "created_at", "items", "recipe_ids"]
        read_only_fields = ["id", "created_at", "items"]

    def validate_recipe_ids(self, recipe_ids):
        if len(set(recipe_ids)) != len(recipe_ids):
            raise serializers.ValidationError("A recipe can only appear once in a plan.")

        user = self.context["request"].user
        available_count = SavedRecipe.objects.filter(
            user=user,
            id__in=recipe_ids,
        ).count()
        if available_count != len(recipe_ids):
            raise serializers.ValidationError(
                "One or more selected recipes are unavailable in your saved recipes."
            )
        return recipe_ids

    def validate(self, attrs):
        if self.instance is None and not attrs.get("recipe_ids"):
            raise serializers.ValidationError(
                {"recipe_ids": "Add at least one saved recipe to create a plan."}
            )
        return attrs

    def create(self, validated_data):
        recipe_ids = validated_data.pop("recipe_ids")
        user = self.context["request"].user
        with transaction.atomic():
            plan = MealPlan.objects.create(user=user, **validated_data)
            self._replace_items(plan, recipe_ids)
        return plan

    def update(self, instance, validated_data):
        recipe_ids = validated_data.pop("recipe_ids", None)
        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            if validated_data:
                instance.save(update_fields=list(validated_data.keys()))
            if recipe_ids is not None:
                self._replace_items(instance, recipe_ids)
        return instance

    @staticmethod
    def _replace_items(plan, recipe_ids):
        recipes = {
            recipe.id: recipe
            for recipe in SavedRecipe.objects.filter(
                user=plan.user,
                id__in=recipe_ids,
            )
        }
        if len(recipes) != len(recipe_ids):
            raise serializers.ValidationError(
                {"recipe_ids": "One or more selected recipes are no longer available."}
            )
        plan.items.all().delete()
        MealPlanItem.objects.bulk_create([
            MealPlanItem(meal_plan=plan, recipe=recipes[recipe_id], order=order)
            for order, recipe_id in enumerate(recipe_ids)
        ])
        plan._prefetched_objects_cache = {}




