"""
Загрузка демонстрационных данных: пользователи, клиенты, заявки.
Запуск: python manage.py seed_demo
"""
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from dispatch.models import (
    Client,
    Equipment,
    RequestPriority,
    RequestStatus,
    ServiceRequest,
    Specialist,
    User,
    UserRole,
)


class Command(BaseCommand):
    help = "Создаёт демо-пользователей, клиентов, оборудование и заявки"

    def handle(self, *args, **options):
        dispatcher, _ = User.objects.get_or_create(
            username="dispatcher",
            defaults={
                "email": "disp@example.com",
                "role": UserRole.DISPATCHER,
                "first_name": "Иван",
                "last_name": "Диспетчеров",
            },
        )
        dispatcher.set_password("demo123")
        dispatcher.role = UserRole.DISPATCHER
        dispatcher.save()

        def ensure_specialist(username, first, last, spec, phone):
            u, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@example.com",
                    "role": UserRole.SPECIALIST,
                    "first_name": first,
                    "last_name": last,
                },
            )
            u.set_password("demo123")
            u.role = UserRole.SPECIALIST
            u.save()
            s, _ = Specialist.objects.get_or_create(
                user=u,
                defaults={"specialization": spec, "phone": phone, "is_active": True},
            )
            s.specialization = spec
            s.phone = phone
            s.is_active = True
            s.save()
            return s

        s1 = ensure_specialist("spec1", "Пётр", "Мастеров", "холодильное оборудование", "+79001112233")
        s2 = ensure_specialist("spec2", "Сергей", "Ремонтов", "стиральные машины", "+79004445566")

        c1, _ = Client.objects.get_or_create(
            phone="+74951234567",
            defaults={
                "name": 'ООО "Торговый дом"',
                "address": "Москва, ул. Примерная, д. 1",
                "email": "info@td.example",
            },
        )
        c2, _ = Client.objects.get_or_create(
            phone="+78127778899",
            defaults={
                "name": "Иванов Иван Иванович",
                "address": "Санкт-Петербург, пр. Невский, 100",
                "email": "ivan@mail.example",
            },
        )

        e1, _ = Equipment.objects.get_or_create(
            client=c1,
            serial_number="SN-HOL-001",
            defaults={
                "name": "Холодильник промышленный",
                "type": "холодильное оборудование",
                "last_repair_date": date.today() - timedelta(days=120),
            },
        )
        e2, _ = Equipment.objects.get_or_create(
            client=c1,
            serial_number="SN-HOL-002",
            defaults={
                "name": "Морозильная камера",
                "type": "холодильное оборудование",
                "last_repair_date": None,
            },
        )
        e3, _ = Equipment.objects.get_or_create(
            client=c2,
            serial_number="SN-WM-900",
            defaults={
                "name": "Стиральная машина LG",
                "type": "стиральные машины",
                "last_repair_date": date.today() - timedelta(days=30),
            },
        )

        ServiceRequest.objects.get_or_create(
            client=c1,
            equipment=e1,
            description="Не морозит, шум компрессора холодильного оборудования",
            defaults={
                "specialist": s1,
                "priority": RequestPriority.HIGH,
                "status": RequestStatus.ON_SITE,
            },
        )
        ServiceRequest.objects.get_or_create(
            client=c1,
            equipment=e2,
            description="Неисправность термостата морозильной камеры",
            defaults={
                "specialist": s1,
                "priority": RequestPriority.MEDIUM,
                "status": RequestStatus.ASSIGNED,
            },
        )
        ServiceRequest.objects.get_or_create(
            client=c2,
            equipment=e3,
            description="Стиральная машина не сливает воду, ошибка по датчику",
            defaults={
                "specialist": s2,
                "priority": RequestPriority.LOW,
                "status": RequestStatus.NEW,
            },
        )
        ServiceRequest.objects.get_or_create(
            client=c2,
            equipment=e3,
            description="Повторная диагностика после замены насоса стиральной машины",
            defaults={
                "specialist": s2,
                "priority": RequestPriority.MEDIUM,
                "status": RequestStatus.COMPLETED,
            },
        )

        from dispatch.models import RepairHistory

        done = ServiceRequest.objects.filter(
            description="Повторная диагностика после замены насоса стиральной машины"
        ).first()
        if done:
            RepairHistory.objects.get_or_create(
                request=done,
                defaults={
                    "repair_details": "Замена сливного насоса, проверка утечек",
                    "materials_used": "Насос OEM",
                    "time_spent_minutes": 90,
                },
            )
            if not done.completed_at:
                done.completed_at = timezone.now() - timedelta(days=2)
                done.save(update_fields=["completed_at"])

        self.stdout.write(self.style.SUCCESS("Готово. dispatcher/demo123, spec1/demo123, spec2/demo123"))
