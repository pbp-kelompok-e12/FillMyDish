from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from .models import MealPlan
from .serializers import MealPlanSerializer


class MealPlanViewSet(ModelViewSet):
    serializer_class = MealPlanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            MealPlan.objects.filter(user=self.request.user)
            .order_by("-created_at")
            .prefetch_related("items__recipe")
        )
