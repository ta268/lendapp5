from datetime import timedelta

from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter

from .models import Equipment, Loan
from .serializers import EquipmentSerializer, LoanSerializer


class EquipmentViewSet(viewsets.ModelViewSet):
    queryset = Equipment.objects.select_related("category")
    serializer_class = EquipmentSerializer

    @action(detail=True, methods=["post"])  # /api/equipment/1/lend/
    def lend(self, request, pk=None):
        item = self.get_object()
        if item.status != "available":
            return Response({"detail": "すでに貸出中です"}, status=400)
        Loan.objects.create(
            equipment=item,
            borrower=request.user,
            due_date=timezone.localdate() + timedelta(days=7),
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
        return Loan.objects.filter(borrower=self.request.user).select_related("equipment")


router = DefaultRouter()
router.register("equipment", EquipmentViewSet, basename="equipment")
router.register("my-loans", MyLoanViewSet, basename="my-loan")