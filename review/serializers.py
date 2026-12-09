from rest_framework import serializers

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    rating = serializers.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Review
        fields = ('id', 'author', 'message', 'rating', 'created_at', 'is_owner')
        read_only_fields = ('id', 'created_at')

    def get_author(self, review):
        profile = getattr(review.user, 'profile', None)
        return (profile.username if profile else '') or review.user.username

    def get_is_owner(self, review):
        return review.user_id == self.context['request'].user.pk

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save(update_fields=[*validated_data, 'updated_at'])
        return instance
