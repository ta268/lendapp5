from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Category, Equipment, Loan

User = get_user_model()


class EquipmentAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="password123")
        self.other_user = User.objects.create_user(username="bob", password="password123")
        self.staff = User.objects.create_user(
            username="admin", password="password123", is_staff=True
        )

        self.cat_pc = Category.objects.create(name="PC")
        self.cat_cable = Category.objects.create(name="ケーブル")

        self.note_pc = Equipment.objects.create(
            name="ノートPC", location="A棚", category=self.cat_pc
        )
        self.projector = Equipment.objects.create(
            name="プロジェクター", location="会議室", category=self.cat_cable
        )

    def test_equipment_list(self):
        res = self.client.get("/api/equipment/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 2)

    def test_equipment_create_needs_login(self):
        data = {"name": "三脚", "location": "倉庫"}
        res = self.client.post("/api/equipment/", data)
        self.assertEqual(res.status_code, 403)
        self.client.force_authenticate(self.user)
        res = self.client.post("/api/equipment/", data)
        self.assertEqual(res.status_code, 201)

    def test_categories_list_and_create(self):
        # 未ログインでも一覧取得できる
        res = self.client.get("/api/categories/")
        self.assertEqual(res.status_code, 200)
        names = [c["name"] for c in res.data["results"]]
        self.assertEqual(names, ["PC", "ケーブル"])

        # 未ログインでは作成できない
        res = self.client.post("/api/categories/", {"name": "モニター"}, format="json")
        self.assertEqual(res.status_code, 403)

        # ログインすれば作成できる
        self.client.force_authenticate(user=self.user)
        res = self.client.post("/api/categories/", {"name": "モニター"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["name"], "モニター")
        self.assertTrue(Category.objects.filter(name="モニター").exists())

    def test_equipment_search(self):
        res = self.client.get("/api/equipment/?search=ノート")
        self.assertEqual(res.status_code, 200)
        results = res.data["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "ノートPC")

    def test_my_loans_filter_returned(self):
        today = timezone.localdate()
        unreturned = Loan.objects.create(
            equipment=self.note_pc,
            borrower=self.user,
            due_date=today + timedelta(days=5),
        )
        returned = Loan.objects.create(
            equipment=self.projector,
            borrower=self.user,
            due_date=today + timedelta(days=3),
            returned_at=timezone.now(),
        )
        # 他人の貸出は混ざらないこと
        Loan.objects.create(
            equipment=self.projector,
            borrower=self.other_user,
            due_date=today + timedelta(days=2),
        )

        self.client.force_authenticate(user=self.user)

        res_unreturned = self.client.get("/api/my-loans/?returned=false")
        self.assertEqual(res_unreturned.status_code, 200)
        self.assertEqual([item["id"] for item in res_unreturned.data["results"]], [unreturned.id])

        res_returned = self.client.get("/api/my-loans/?returned=true")
        self.assertEqual(res_returned.status_code, 200)
        self.assertEqual([item["id"] for item in res_returned.data["results"]], [returned.id])

        res_all = self.client.get("/api/my-loans/")
        self.assertEqual(res_all.status_code, 200)
        self.assertEqual(len(res_all.data["results"]), 2)

    def test_lend_with_custom_days(self):
        self.client.force_authenticate(user=self.user)
        today = timezone.localdate()

        # days 指定あり（1〜14日の範囲内）
        res = self.client.post(
            f"/api/equipment/{self.note_pc.id}/lend/", {"days": 10}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["status"], "lent")
        self.assertEqual(res.data["due_date"], today + timedelta(days=10))

        # days 省略時はデフォルト7日
        res_default = self.client.post(
            f"/api/equipment/{self.projector.id}/lend/", {}, format="json"
        )
        self.assertEqual(res_default.status_code, 200)
        self.assertEqual(res_default.data["due_date"], today + timedelta(days=7))

    def test_lend_with_invalid_days_returns_400(self):
        self.client.force_authenticate(user=self.user)

        for invalid_days in [0, -1, 15, "abc", 3.5, True, None]:
            res = self.client.post(
                f"/api/equipment/{self.note_pc.id}/lend/",
                {"days": invalid_days},
                format="json",
            )
            self.assertEqual(res.status_code, 400, msg=f"days={invalid_days!r}")

        self.note_pc.refresh_from_db()
        self.assertEqual(self.note_pc.status, "available")

    def test_overdue_loans_staff_only(self):
        today = timezone.localdate()
        overdue = Loan.objects.create(
            equipment=self.note_pc,
            borrower=self.user,
            due_date=today - timedelta(days=1),
        )
        # 期限切れだが返却済み -> 対象外
        Loan.objects.create(
            equipment=self.projector,
            borrower=self.user,
            due_date=today - timedelta(days=2),
            returned_at=timezone.now(),
        )
        # 返却予定日が今日（まだ期限切れではない） -> 対象外
        Loan.objects.create(
            equipment=self.projector,
            borrower=self.other_user,
            due_date=today,
        )

        # 未ログインは 403
        res_anon = self.client.get("/api/overdue-loans/")
        self.assertEqual(res_anon.status_code, 403)

        # 一般ユーザーは 403
        self.client.force_authenticate(user=self.user)
        res_user = self.client.get("/api/overdue-loans/")
        self.assertEqual(res_user.status_code, 403)

        # スタッフは 200 で期限切れ・未返却のみ取得
        self.client.force_authenticate(user=self.staff)
        res_staff = self.client.get("/api/overdue-loans/")
        self.assertEqual(res_staff.status_code, 200)
        results = res_staff.data["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], overdue.id)
        self.assertEqual(results[0]["borrower_name"], "alice")
