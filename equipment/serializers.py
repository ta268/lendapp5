from rest_framework import serializers

from .models import Category, Equipment, Loan


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class EquipmentSerializer(serializers.ModelSerializer):
    category_name = serializers.StringRelatedField(source="category", read_only=True)
    borrower = serializers.SerializerMethodField()  # 計算して返す項目
    due_date = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = ["id", "name", "location", "category", "category_name", "status", "borrower", "due_date"]
        read_only_fields = ["status"]  # 状態は貸出・返却で変える

    # 備品名の入力チェック（validate_ + 項目名）
    def validate_name(self, value):
        if len(value.strip()) < 2:
            raise serializers.ValidationError("備品名は2文字以上にしてください")
        return value

    def get_borrower(self, obj):
        loan = obj.current_loan
        return loan.borrower.username if loan else None

    def get_due_date(self, obj):
        loan = obj.current_loan
        return loan.due_date if loan else None


class LoanSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    borrower_name = serializers.CharField(source="borrower.username", read_only=True)

    class Meta:
        model = Loan
        fields = [
            "id",
            "equipment",
            "equipment_name",
            "borrower",
            "borrower_name",
            "borrowed_at",
            "due_date",
            "returned_at",
        ]
