from django.urls import path
from .views import (
    home,
    book_table,
    my_bookings,
    cancel_my_booking,
    staff_dashboard,
    update_booking_status,
    delete_booking,
    delete_all_bookings,
    dismiss_notification,
    clear_notifications,
    admin_sections_view,
    add_table_quick,
    add_seat_category,
    delete_seat_category,
    delete_table,
    admin_timings_view as admin_manage_timings,
    toggle_timeslot,
    delete_timeslot,
    toggle_day_off,
)


urlpatterns = [
    path('', home, name='home'),

    path(
        'book/',
        book_table,
        name='book_table'
    ),

    path(
        'my-bookings/',
        my_bookings,
        name='my_bookings'
    ),

    path(
        'booking/cancel/<int:booking_id>/',
        cancel_my_booking,
        name='cancel_booking'
    ),


    # ---------------------------------------------------------
    # TABLE MANAGEMENT
    # ---------------------------------------------------------

    path(
        'manage-tables/',
        admin_sections_view,
        name='admin_sections'
    ),

    path(
        'manage-tables/add-category/',
        add_seat_category,
        name='add_seat_category'
    ),

    path(
        'manage-tables/add/<int:category_id>/',
        add_table_quick,
        name='add_table_quick'
    ),

    path(
        'manage-tables/delete-category/<int:category_id>/',
        delete_seat_category,
        name='delete_seat_category'
    ),

    path(
        'manage-tables/delete-table/<int:table_id>/',
        delete_table,
        name='delete_table'
    ),


    # ---------------------------------------------------------
    # TIME SLOT / OPERATING DAY MANAGEMENT
    # ---------------------------------------------------------

    # Keep the original URL name so existing templates continue
    # to work.
    path(
        'admin-panel/timings/',
        admin_manage_timings,
        name='admin_manage_timings'
    ),

    # Alias used by the newer Day Off functionality.
    # This points to the exact same view and URL.
    path(
        'admin-panel/timings/',
        admin_manage_timings,
        name='admin_timings'
    ),

    path(
        'admin-panel/timings/toggle/<int:slot_id>/',
        toggle_timeslot,
        name='toggle_timeslot'
    ),

    path(
        'admin-panel/timings/delete/<int:slot_id>/',
        delete_timeslot,
        name='delete_timeslot'
    ),

    path(
        'admin-panel/timings/day-off/<str:date_str>/',
        toggle_day_off,
        name='toggle_day_off'
    ),


    # ---------------------------------------------------------
    # STAFF DASHBOARD / BOOKING MANAGEMENT
    # ---------------------------------------------------------

    path(
        'staff-dashboard/',
        staff_dashboard,
        name='staff_dashboard'
    ),

    path(
        'update-status/<int:booking_id>/<str:new_status>/',
        update_booking_status,
        name='update_status'
    ),

    path(
        'delete-booking/<int:booking_id>/',
        delete_booking,
        name='delete_booking'
    ),

    path(
        'staff-dashboard/delete-all/',
        delete_all_bookings,
        name='delete_all_bookings'
    ),


    # ---------------------------------------------------------
    # NOTIFICATIONS
    # ---------------------------------------------------------

    path(
        'dismiss-notification/<int:notification_id>/',
        dismiss_notification,
        name='dismiss_notification'
    ),

    path(
        'clear-notifications/',
        clear_notifications,
        name='clear_notifications'
    ),
]