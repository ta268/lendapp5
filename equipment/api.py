from datetime import timedelta

from django.utils import timezone
from rest_framework import filters, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter

from .models import Category, Equipment, Loan
from .serializers import CategorySerializer, EquipmentSerializer, LoanSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.order_by("id")
    serializer_class = CategorySerializer


class EquipmentViewSet(viewsets.ModelViewSet):
    queryset = Equipment.objects.select_related("category")
    serializer_class = EquipmentSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "location", "category__name"]

    @action(detail=True, methods=["post"])  # /api/equipment/1/lend/
    def lend(self, request, pk=None):
        item = self.get_object()
        if item.status != "available":
            return Response({"detail": "すでに貸出中です"}, status=400)

        raw_days = request.data.get("days", 7)
        if isinstance(raw_days, (bool, float)):
            return Response({"detail": "貸出日数は1〜14の整数で指定してください"}, status=400)
        try:
            days = int(raw_days)
        except (TypeError, ValueError):
            return Response({"detail": "貸出日数は1〜14の整数で指定してください"}, status=400)
        if not (1 <= days <= 14):
            return Response({"detail": "貸出日数は1〜14日で指定してください"}, status=400)

        Loan.objects.create(
            equipment=item,
            borrower=request.user,
            due_date=timezone.localdate() + timedelta(days=days),
        )
        item.status = "lent"
        item.save()
        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=["post"], url_path="return")  # /api/equipment/1/return/
    def return_(self, request, pk=None):  # return は予約語なので return_
        item = self.get_object()
        loan = item.current_loan
        if loan is None:
            return Response({"detail": "貸出中ではありません"}, status=400)
        if loan.borrower != request.user and not request.user.is_staff:
            return Response({"detail": "借りた本人だけが返却できます"}, status=403)
        loan.returned_at = timezone.now()
        loan.save()
        item.status = "available"
        item.save()
        return Response(self.get_serializer(item).data)


class MyLoanViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LoanSerializer
    permission_classes = [permissions.IsAuthenticated]  # ログイン必須

    def get_queryset(self):
        qs = Loan.objects.filter(borrower=self.request.user).select_related(
            "equipment", "borrower"
        )
        returned = self.request.query_params.get("returned")
        if returned is not None:
            if returned.lower() == "false":
                qs = qs.filter(returned_at__isnull=True)
            elif returned.lower() == "true":
                qs = qs.filter(returned_at__isnull=False)
        return qs


class OverdueLoanViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LoanSerializer
    permission_classes = [permissions.IsAdminUser]  # スタッフ専用

    def get_queryset(self):
        return (
            Loan.objects.filter(
                returned_at__isnull=True,
                due_date__lt=timezone.localdate(),
            )
            .select_related("equipment", "borrower")
            .order_by("due_date")
        )


router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("equipment", EquipmentViewSet, basename="equipment")
router.register("my-loans", MyLoanViewSet, basename="my-loan")
router.register("overdue-loans", OverdueLoanViewSet, basename="overdue-loan")
