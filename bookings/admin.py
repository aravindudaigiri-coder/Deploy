from django.contrib import admin
from .models import TableCategory, Table, TimeSlot, Booking, Notification

class TableInline(admin.TabularInline):
    model = Table
    extra = 0  # Starts with 0 empty rows until you click '+ Add another Table'
    readonly_fields = ('name',)
    fields = ('name', 'is_active')

@admin.register(TableCategory)
class TableCategoryAdmin(admin.ModelAdmin):
    list_display = ('section', 'capacity', 'table_count')  
    list_filter = ('section', 'capacity')                       
    inlines = [TableInline]

    def table_count(self, obj):
        return obj.tables.count()
    table_count.short_description = "Number of Tables"

@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    # Added 'meal_category' here so you can see and filter slots by meal period in Admin
    list_display = ('meal_category', 'time_label', 'is_active')
    list_filter = ('meal_category', 'is_active')
    search_fields = ('time_label',)

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('customer', 'table', 'booking_date', 'time_slot', 'guest_count', 'status')
    list_filter = ('status', 'booking_date', 'time_slot')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'message', 'is_read', 'created_at')  # <--- Changed 'customer' to 'user' and added details
    list_filter = ('is_read', 'created_at')
    search_fields = ('user__username', 'message')