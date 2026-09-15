import string
from django.db import models
from django.conf import settings
from django.utils import timezone


class TimeSlot(models.Model):
    MEAL_CATEGORIES = [
        ('Breakfast', 'Morning Awakening (Breakfast)'),
        ('Lunch', 'Midday Feast (Lunch)'),
        ('High Tea', 'Evening High Tea'),
        ('Dinner', 'Night Dining (Dinner)'),
    ]

    date = models.DateField(default=timezone.now)
    meal_category = models.CharField(max_length=20, choices=MEAL_CATEGORIES, default='Lunch')
    time_label = models.CharField(max_length=50, help_text="e.g., 12:00 PM to 01:30 PM")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.date} - [{self.meal_category}] {self.time_label}"


class DayOff(models.Model):
    date = models.DateField(unique=True)
    reason = models.CharField(
        max_length=200,
        blank=True,
        default='',
        help_text="Optional reason, e.g. Holiday, Maintenance, Private Event"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date']
        verbose_name = "Day Off"
        verbose_name_plural = "Days Off"

    def __str__(self):
        return f"Day Off - {self.date}"


# 1. THE FOLDER (Seat Count & Section)
class TableCategory(models.Model):
    SECTION_CHOICES = (
        ('General', 'General Dining'),
        ('Family', 'Family Section'),
        ('Banquet', 'Banquet Section'),
    )

    section = models.CharField(max_length=20, choices=SECTION_CHOICES, default='General')
    capacity = models.IntegerField(help_text="Number of seats")

    class Meta:
        verbose_name = "Table Folder (Seat Count)"
        verbose_name_plural = "Tables"
        unique_together = ('section', 'capacity')

    def __str__(self):
        return f"{self.section} - {self.capacity} Seats"


# 2. THE FILE (The individual table inside the folder)
class Table(models.Model):
    category = models.ForeignKey(
        TableCategory,
        on_delete=models.CASCADE,
        related_name='tables'
    )
    name = models.CharField(
        max_length=50,
        blank=True,
        unique=True,
        help_text="Auto-generated"
    )
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.name:
            if self.category.section == 'Banquet':
                prefix = f"B{self.category.capacity}"
            elif self.category.section == 'General':
                prefix = f"G{self.category.capacity}"
            else:
                prefix = f"F{self.category.capacity}"

            existing_names = Table.objects.filter(
                name__startswith=prefix
            ).values_list('name', flat=True)

            used_letters = [
                n[len(prefix):]
                for n in existing_names
                if len(n) > len(prefix)
            ]

            next_char = 'A'
            for char in string.ascii_uppercase:
                if char not in used_letters:
                    next_char = char
                    break

            self.name = f"{prefix}{next_char}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Booking(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Confirmed', 'Confirmed'),
        ('Cancelled', 'Cancelled'),
        ('Completed', 'Completed'),
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    # SET_NULL ensures deleting a table will NOT delete the booking history
    table = models.ForeignKey(
        Table,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    booking_date = models.DateField()
    time_slot = models.CharField(max_length=50)
    guest_count = models.IntegerField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )
    special_requests = models.TextField(blank=True, null=True)

    def __str__(self):
        table_name = self.table.name if self.table else "Deleted Table"
        return f"{self.customer.username} - {table_name} on {self.booking_date}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}: {self.message[:30]}"
