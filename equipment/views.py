from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import EquipmentForm
from .models import Equipment, Loan

#4で追加
from django.contrib import messages
from django.http import JsonResponse

# 一覧（ログイン不要）
def equipment_list(request):
    items = Equipment.objects.select_related("category")
    return render(request, "equipment/list.html", {"items": items})


# 登録
@login_required
def equipment_create(request):
    if request.method == "POST":
        form = EquipmentForm(request.POST)
        if form.is_valid():
            item = form.save()
            messages.success(request, f"{item.name} を登録しました")
            return redirect("equipment:list")
    else:
        form = EquipmentForm()
    return render(request, "equipment/form.html", {"form": form})


# 編集（instance=item が「更新」の目印）
@login_required
def equipment_update(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f"{item.name} を更新しました")
            return redirect("equipment:list")
    else:
        form = EquipmentForm(instance=item)
    return render(request, "equipment/form.html", {"form": form})


# 削除（GET は確認画面、POST で削除）
@login_required
def equipment_delete(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        item.delete()
        messages.success(request, f"{item.name} を削除しました")
        return redirect("equipment:list")
    return render(request, "equipment/confirm_delete.html", {"item": item})


# 貸出（Loan を1件作り、状態を lent にする）
@login_required
def equipment_lend(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST" and item.status == "available":
        loan = Loan.objects.create(
            equipment=item,
            borrower=request.user,
            due_date=timezone.localdate() + timedelta(days=7),
        )
        item.status = "lent"
        item.save()
        messages.success(request, f"{item.name} を貸し出しました（返却予定：{loan.due_date}）")
    return redirect("equipment:list")


# 返却（履歴は消さず、returned_at に時刻を入れる）
@login_required
def equipment_return(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        loan = item.current_loan
        # 借りた本人（または管理スタッフ）だけが返却できる
        if loan and loan.borrower != request.user and not request.user.is_staff:
            messages.error(
                request,
                f"{item.name} は {loan.borrower.username} さんが借りています。返却できません",
            )
            return redirect("equipment:list")
        if loan:
            loan.returned_at = timezone.now()
            loan.save()
        item.status = "available"
        item.save()
        messages.success(request, f"{item.name} を返却しました（返却日：{loan.returned_at}）")
    return redirect("equipment:list")


# 自分の貸出
@login_required
def my_loans(request):
    loans = Loan.objects.filter(borrower=request.user).select_related("equipment")
    return render(request, "equipment/my_loans.html", {"loans": loans})


# ---- JSON API（HTML ではなく、データだけを返す） ----
JSON_OPTIONS = {"ensure_ascii": False}  # 日本語をそのまま表示する

def _to_dict(item):
    loan = item.current_loan
    return {
        "id": item.pk,
        "name": item.name,
        "location": item.location,
        "category": item.category.name if item.category else None,
        "status": item.status,
        "borrower": loan.borrower.username if loan else None,
        "due_date": loan.due_date.isoformat() if loan else None,
    }

def api_equipment_list(request):
    items = Equipment.objects.select_related("category")
    data = {"count": items.count(), "results": [_to_dict(i) for i in items]}
    return JsonResponse(data, json_dumps_params=JSON_OPTIONS)


def api_equipment_detail(request, pk):
    item = Equipment.objects.filter(pk=pk).first()
    if item is None:
        return JsonResponse(
            {"error": "見つかりません"}, status=404, json_dumps_params=JSON_OPTIONS
        )
    return JsonResponse(_to_dict(item), json_dumps_params=JSON_OPTIONS)


def api_my_loans(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "ログインが必要です"}, status=403, json_dumps_params=JSON_OPTIONS
        )
    loans = Loan.objects.filter(borrower=request.user).select_related("equipment")
    results = [
        {
            "id": loan.pk,
            "equipment": loan.equipment.name,
            "due_date": loan.due_date.isoformat(),
            "returned": loan.returned_at is not None,
        }
        for loan in loans
    ]
    return JsonResponse({"results": results}, json_dumps_params=JSON_OPTIONS)
