from django.contrib import admin

from .models import Category, Equipment, Loan


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "category", "status")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("equipment", "borrower", "borrowed_at", "due_date", "returned_at")
