from datetime import datetime, timedelta
from django.utils import timezone
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .forms import BookingForm, SignUpForm
from .models import Booking, Notification, TableCategory, Table, TimeSlot, DayOff


def home(request):
    return render(request, 'home.html')


def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = 'customer'
            user.save()
            return redirect('login')
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form': form})


def parse_slot_time(time_label):
    if not time_label:
        return None

    cleaned = time_label.strip().upper()

    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M", "%I %p"):
        try:
            return datetime.strptime(cleaned, fmt).time()
        except ValueError:
            continue

    return None


@login_required
def book_table(request):
    local_now = datetime.now()
    today = local_now.date()
    current_time = local_now.time()

    date_str = request.GET.get('date')

    if date_str:
        try:
            selected_date = datetime.strptime(
                date_str,
                '%Y-%m-%d'
            ).date()
        except ValueError:
            selected_date = today
    else:
        selected_date = today

    tomorrow_date = today + timedelta(days=1)

    time_slots = TimeSlot.objects.filter(
        date=selected_date,
        is_active=True
    )

    is_today_closed = False

    if selected_date == today:
        active_future_slots = 0

        for slot in time_slots:
            st = parse_slot_time(slot.time_label)

            if st and st > current_time:
                active_future_slots += 1

        if not time_slots.exists() or active_future_slots == 0:
            is_today_closed = True

    if request.method == 'POST':
        form = BookingForm(request.POST)

        if form.is_valid():
            booking = form.save(commit=False)

            if DayOff.objects.filter(
                date=booking.booking_date
            ).exists():
                form.add_error(
                    'booking_date',
                    'We are closed for the selected day. Please select another date.'
                )

                return render(request, 'book_table.html', {
                    'form': form,
                    'is_today_closed': is_today_closed,
                    'selected_date': selected_date,
                    'tomorrow_date': tomorrow_date,
                    'booking_success': False,
                })

            booking.customer = request.user

            # Permanently store the selected table details.
            if booking.table:
                booking.table_name_snapshot = booking.table.name

                if booking.table.category:
                    booking.table_section_snapshot = (
                        booking.table.category.section
                    )
                    booking.table_capacity_snapshot = (
                        booking.table.category.capacity
                    )

            # Prevent booking a time that has already passed today.
            try:
                selected_time = parse_slot_time(booking.time_slot)

                if (
                    selected_time
                    and booking.booking_date == today
                    and selected_time < current_time
                ):
                    form.add_error(
                        'time_slot',
                        'You cannot book a time slot that has already passed for today.'
                    )

                    return render(request, 'book_table.html', {
                        'form': form,
                        'is_today_closed': is_today_closed,
                        'selected_date': selected_date,
                        'tomorrow_date': tomorrow_date
                    })

            except Exception:
                pass

            # Validate guest count against table capacity.
            try:
                guest_count = int(booking.guest_count)
                table_capacity = booking.table.category.capacity

                if guest_count > table_capacity:
                    form.add_error(
                        'table',
                        f'Selected table only seats {table_capacity}, but you have {guest_count} guests.'
                    )

                    return render(request, 'book_table.html', {
                        'form': form,
                        'is_today_closed': is_today_closed,
                        'selected_date': selected_date,
                        'tomorrow_date': tomorrow_date
                    })

                if table_capacity - guest_count > 3 and table_capacity > 4:
                    form.add_error(
                        'guest_count',
                        f'A {table_capacity}-seat table cannot be booked for only {guest_count} guests.'
                    )

                    return render(request, 'book_table.html', {
                        'form': form,
                        'is_today_closed': is_today_closed,
                        'selected_date': selected_date,
                        'tomorrow_date': tomorrow_date
                    })

            except (ValueError, TypeError, AttributeError):
                pass

            # Prevent overlapping bookings for the same table.
            try:
                new_time = parse_slot_time(booking.time_slot)

                if new_time:
                    new_dt_start = datetime.combine(
                        booking.booking_date,
                        new_time
                    )
                    new_dt_end = new_dt_start + timedelta(hours=1)

                    existing_bookings = Booking.objects.filter(
                        table=booking.table,
                        booking_date=booking.booking_date,
                        status__in=['Pending', 'Confirmed']
                    )

                    overlap_found = False

                    for existing in existing_bookings:
                        ex_time = parse_slot_time(existing.time_slot)

                        if ex_time:
                            ex_dt_start = datetime.combine(
                                existing.booking_date,
                                ex_time
                            )
                            ex_dt_end = ex_dt_start + timedelta(hours=1)

                            if (
                                new_dt_start < ex_dt_end
                                and new_dt_end > ex_dt_start
                            ):
                                overlap_found = True
                                break

                    if overlap_found:
                        form.add_error(
                            'time_slot',
                            'This table already has a conflicting booking within 1 hour of this time slot.'
                        )

                        return render(request, 'book_table.html', {
                            'form': form,
                            'is_today_closed': is_today_closed,
                            'selected_date': selected_date,
                            'tomorrow_date': tomorrow_date
                        })

            except Exception:
                pass

            booking.status = 'Confirmed'
            booking.save()

            Notification.objects.create(
                user=request.user,
                message=(
                    f"Your booking for {booking.booked_table_name} "
                    f"on {booking.booking_date} at {booking.time_slot} "
                    f"has been automatically Confirmed!"
                )
            )

            return render(request, 'book_table.html', {
                'form': form,
                'is_today_closed': is_today_closed,
                'selected_date': selected_date,
                'tomorrow_date': tomorrow_date,
                'booking_success': True,
                'booking': booking,
            })

    else:
        form = BookingForm(
            initial={'booking_date': selected_date}
        )

    return render(request, 'book_table.html', {
        'form': form,
        'is_today_closed': is_today_closed,
        'selected_date': selected_date,
        'tomorrow_date': tomorrow_date
    })


@login_required
def my_bookings(request):
    bookings = Booking.objects.filter(
        customer=request.user
    )

    notifications = Notification.objects.filter(
        user=request.user
    )

    return render(request, 'my_bookings.html', {
        'bookings': bookings,
        'notifications': notifications
    })


@login_required
def cancel_my_booking(request, booking_id):
    booking = get_object_or_404(
        Booking,
        id=booking_id,
        customer=request.user
    )

    if booking.status in ['Pending', 'Confirmed']:
        booking.status = 'Cancelled'
        booking.save()

        Notification.objects.create(
            user=request.user,
            message=(
                f"Your booking for {booking.booked_table_name} "
                f"on {booking.booking_date} at {booking.time_slot} "
                f"has been cancelled successfully."
            )
        )

    return redirect('my_bookings')


@login_required
def dismiss_notification(request, notification_id):
    notification = get_object_or_404(
        Notification,
        id=notification_id,
        user=request.user
    )

    notification.delete()

    referer = request.META.get(
        'HTTP_REFERER',
        reverse('home')
    )

    base_url = referer.split('?')[0]

    return redirect(f"{base_url}?open=notif")


@login_required
def clear_notifications(request):
    Notification.objects.filter(
        user=request.user
    ).delete()

    referer = request.META.get(
        'HTTP_REFERER',
        reverse('home')
    )

    base_url = referer.split('?')[0]

    return redirect(f"{base_url}?open=notif")


def auto_cancel_expired_bookings():
    active_bookings = Booking.objects.filter(
        status='Confirmed'
    )

    now = timezone.now()

    for booking in active_bookings:
        try:
            parsed_time = parse_slot_time(
                booking.time_slot
            )

            if parsed_time:
                booking_datetime = timezone.make_aware(
                    datetime.combine(
                        booking.booking_date,
                        parsed_time
                    )
                )

                if now > booking_datetime + timedelta(hours=2):
                    booking.status = 'Cancelled'
                    booking.save()

                    msg = (
                        f"Your booking for {booking.booked_table_name} "
                        f"on {booking.booking_date} at {booking.time_slot} "
                        f"was automatically cancelled because 2 hours "
                        f"passed without completion."
                    )

                    Notification.objects.create(
                        user=booking.customer,
                        message=msg
                    )

        except Exception:
            continue


@login_required
def staff_dashboard(request):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    auto_cancel_expired_bookings()

    all_bookings = Booking.objects.all().order_by(
        '-booking_date',
        '-time_slot'
    )

    return render(request, 'staff_dashboard.html', {
        'bookings': all_bookings
    })


def save_undo_action(
    request,
    action_type,
    booking,
    previous_status=None
):
    """
    Store the information required to undo the most recent
    booking-management action for this staff session.
    """

    request.session['booking_undo'] = {
        'action': action_type,
        'booking_id': booking.id,
        'previous_status': previous_status,
        'customer_id': booking.customer_id,
        'table_id': booking.table_id,
        'table_name_snapshot': booking.table_name_snapshot,
        'table_section_snapshot': booking.table_section_snapshot,
        'table_capacity_snapshot': booking.table_capacity_snapshot,
        'booking_date': booking.booking_date.isoformat(),
        'time_slot': booking.time_slot,
        'guest_count': booking.guest_count,
        'status': booking.status,
        'special_requests': booking.special_requests or '',
    }

    request.session.modified = True


@login_required
def update_booking_status(request, booking_id, new_status):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    booking = get_object_or_404(
        Booking,
        id=booking_id
    )

    valid_statuses = [
        'Confirmed',
        'Cancelled',
        'Pending',
        'Completed'
    ]

    if new_status not in valid_statuses:
        return redirect('staff_dashboard')

    previous_status = booking.status

    # Save undo information BEFORE changing the booking.
    save_undo_action(
        request,
        'status',
        booking,
        previous_status=previous_status
    )

    # The actual database change happens immediately.
    booking.status = new_status
    booking.save()

    if new_status == 'Completed':
        msg = (
            f"Your booking for {booking.booked_table_name} "
            f"on {booking.booking_date} at {booking.time_slot} "
            f"has been marked as Completed. Thank you!"
        )
    elif new_status == 'Cancelled':
        msg = (
            f"Your booking for {booking.booked_table_name} "
            f"on {booking.booking_date} at {booking.time_slot} "
            f"has been Cancelled by staff."
        )
    else:
        msg = (
            f"Your booking status for {booking.booked_table_name} "
            f"was updated to {new_status}."
        )

    Notification.objects.create(
        user=booking.customer,
        message=msg
    )

    # AJAX request from the dashboard.
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'booking_id': booking.id,
            'status': booking.status,
            'action': 'status'
        })

    return redirect('staff_dashboard')


@login_required
def delete_booking(request, booking_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    booking = get_object_or_404(
        Booking,
        id=booking_id
    )

    # Store the complete booking before deleting it.
    save_undo_action(
        request,
        'delete',
        booking
    )

    msg = (
        f"Your booking for {booking.booked_table_name} "
        f"on {booking.booking_date} at {booking.time_slot} "
        f"was cancelled and removed by administration."
    )

    Notification.objects.create(
        user=booking.customer,
        message=msg
    )

    # Actual deletion happens immediately.
    booking.delete()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'booking_id': booking_id,
            'action': 'delete'
        })

    return redirect('staff_dashboard')


@login_required
def undo_booking_action(request):
    """
    Undo the most recent status change or deletion.

    The database action has already happened. Undo reverses it.
    """

    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return JsonResponse(
            {'success': False, 'error': 'Unauthorized.'},
            status=403
        )

    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'error': 'POST required.'},
            status=405
        )

    undo_data = request.session.get('booking_undo')

    if not undo_data:
        return JsonResponse({
            'success': False,
            'error': 'There is nothing to undo.'
        })

    action = undo_data.get('action')
    booking_id = undo_data.get('booking_id')

    try:
        if action == 'status':
            booking = get_object_or_404(
                Booking,
                id=booking_id
            )

            booking.status = undo_data.get(
                'previous_status',
                booking.status
            )

            booking.save()

            result = {
                'success': True,
                'action': 'status',
                'booking_id': booking.id,
                'status': booking.status
            }

        elif action == 'delete':
            # Do not create a duplicate if the booking already exists.
            existing = Booking.objects.filter(
                id=booking_id
            ).first()

            if existing:
                result = {
                    'success': True,
                    'action': 'delete',
                    'booking_id': existing.id,
                    'status': existing.status
                }
            else:
                booking = Booking(
                    id=booking_id,
                    customer_id=undo_data['customer_id'],
                    table_id=undo_data.get('table_id'),
                    table_name_snapshot=undo_data.get(
                        'table_name_snapshot',
                        ''
                    ),
                    table_section_snapshot=undo_data.get(
                        'table_section_snapshot',
                        ''
                    ),
                    table_capacity_snapshot=undo_data.get(
                        'table_capacity_snapshot'
                    ),
                    booking_date=datetime.strptime(
                        undo_data['booking_date'],
                        '%Y-%m-%d'
                    ).date(),
                    time_slot=undo_data['time_slot'],
                    guest_count=undo_data['guest_count'],
                    status=undo_data['status'],
                    special_requests=undo_data.get(
                        'special_requests',
                        ''
                    )
                )

                booking.save(force_insert=True)

                result = {
                    'success': True,
                    'action': 'delete',
                    'booking_id': booking.id,
                    'status': booking.status
                }

        else:
            result = {
                'success': False,
                'error': 'Invalid undo action.'
            }

    except Exception as exc:
        return JsonResponse({
            'success': False,
            'error': str(exc)
        }, status=400)

    # Clear the undo action after successful reversal.
    request.session.pop('booking_undo', None)
    request.session.modified = True

    return JsonResponse(result)


@login_required
def delete_all_bookings(request):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    bookings = Booking.objects.all()

    notifications = [
        Notification(
            user=booking.customer,
            message=(
                f"Your booking for {booking.booked_table_name} "
                f"on {booking.booking_date} at {booking.time_slot} "
                f"was cancelled and removed by administration."
            )
        )
        for booking in bookings
    ]

    if notifications:
        Notification.objects.bulk_create(
            notifications
        )

    bookings.delete()

    return redirect('staff_dashboard')


@login_required
def admin_sections_view(request):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    fixed_sections = [
        'General',
        'Family',
        'Banquet'
    ]

    sections_data = []
    section_capacities = {}

    for sec_name in fixed_sections:
        categories = TableCategory.objects.filter(
            section__iexact=sec_name
        ).order_by('capacity')

        cat_list = []
        total_tables_count = 0
        caps = []

        for cat in categories:
            tables = Table.objects.filter(
                category=cat,
                is_active=True
            ).order_by('name')

            total_tables_count += tables.count()
            caps.append(cat.capacity)

            cat_list.append({
                'category': cat,
                'tables': tables
            })

        sections_data.append({
            'name': sec_name,
            'categories': cat_list,
            'total_tables': total_tables_count
        })

        section_capacities[sec_name] = caps

    return render(request, 'admin_sections.html', {
        'sections_data': sections_data,
        'section_capacities': section_capacities
    })


@login_required
def add_seat_category(request):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    section = request.GET.get('section')
    capacity_val = request.GET.get('capacity')

    if section and capacity_val:
        try:
            capacity = int(capacity_val)

            TableCategory.objects.get_or_create(
                section=section,
                capacity=capacity
            )

        except ValueError:
            pass

    return redirect('admin_sections')


@login_required
def add_table_quick(request, category_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    category = get_object_or_404(
        TableCategory,
        id=category_id
    )

    section_prefix = (
        category.section[0].upper()
        if category.section
        else 'T'
    )

    capacity_str = str(category.capacity)

    active_tables = category.tables.filter(
        is_active=True
    ).order_by('name')

    if active_tables.exists():
        last_name = active_tables.last().name
        last_letter = last_name[-1] if last_name else 'A'
        next_letter = chr(ord(last_letter) + 1)
    else:
        next_letter = 'A'

    generated_name = (
        f"{section_prefix}{capacity_str}{next_letter}"
    )

    existing_table = category.tables.filter(
        name=generated_name
    ).first()

    if existing_table:
        existing_table.is_active = True
        existing_table.save()
    else:
        Table.objects.create(
            category=category,
            name=generated_name,
            is_active=True
        )

    return redirect('admin_sections')


@login_required
def delete_seat_category(request, category_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    category = get_object_or_404(
        TableCategory,
        id=category_id
    )

    category.delete()

    return redirect('admin_sections')


@login_required
def delete_table(request, table_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    table = get_object_or_404(
        Table,
        id=table_id
    )

    table.is_active = False
    table.save()

    return redirect('admin_sections')


@login_required
def admin_timings_view(request):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    date_str = request.GET.get('date')

    local_now = datetime.now()
    today = local_now.date()
    current_time = local_now.time()

    if date_str:
        try:
            selected_date = datetime.strptime(
                date_str,
                '%Y-%m-%d'
            ).date()
        except ValueError:
            selected_date = today
    else:
        selected_date = today

    date_list = [
        today + timedelta(days=i)
        for i in range(10)
    ]

    default_timings = {
        'Breakfast': [
            '08:00 AM',
            '08:30 AM',
            '09:00 AM',
            '09:30 AM',
            '10:00 AM',
            '10:30 AM',
            '11:00 AM'
        ],
        'Lunch': [
            '12:00 PM',
            '12:30 PM',
            '01:00 PM',
            '01:30 PM',
            '02:00 PM',
            '02:30 PM',
            '03:00 PM'
        ],
        'High Tea': [
            '04:00 PM',
            '04:30 PM',
            '05:00 PM',
            '05:30 PM',
            '06:00 PM'
        ],
        'Dinner': [
            '07:00 PM',
            '07:30 PM',
            '08:00 PM',
            '08:30 PM',
            '09:00 PM',
            '09:30 PM',
            '10:00 PM'
        ]
    }

    is_day_off = DayOff.objects.filter(
        date=selected_date
    ).exists()

    if selected_date == today:
        for slot in TimeSlot.objects.filter(
            date=selected_date
        ):
            slot_time = parse_slot_time(
                slot.time_label
            )

            if slot_time and slot_time < current_time:
                slot.delete()

    if not is_day_off:
        for cat, times in default_timings.items():
            for t in times:
                if selected_date == today:
                    slot_time = parse_slot_time(t)

                    if slot_time and slot_time < current_time:
                        continue

                TimeSlot.objects.get_or_create(
                    date=selected_date,
                    meal_category=cat,
                    time_label=t,
                    defaults={'is_active': True}
                )

    time_slots = TimeSlot.objects.filter(
        date=selected_date
    ).order_by('id')

    valid_slot_ids = []

    for slot in time_slots:
        if selected_date == today:
            slot_time = parse_slot_time(
                slot.time_label
            )

            if slot_time and slot_time < current_time:
                slot.delete()
                continue

        valid_slot_ids.append(slot.id)

    filtered_time_slots = time_slots.filter(
        id__in=valid_slot_ids
    )

    if is_day_off:
        TimeSlot.objects.filter(
            date=selected_date
        ).update(is_active=False)

        filtered_time_slots = TimeSlot.objects.filter(
            date=selected_date,
            id__in=valid_slot_ids
        ).order_by('id')

    meal_groups = {
        'Breakfast': filtered_time_slots.filter(
            meal_category='Breakfast'
        ),
        'Lunch': filtered_time_slots.filter(
            meal_category='Lunch'
        ),
        'High Tea': filtered_time_slots.filter(
            meal_category='High Tea'
        ),
        'Dinner': filtered_time_slots.filter(
            meal_category='Dinner'
        ),
    }

    disabled_dates = TimeSlot.objects.filter(
        is_active=False,
        date__gte=today
    ).values_list(
        'date',
        flat=True
    ).distinct().order_by('date')

    disabled_filter_date = None
    disabled_date_str = request.GET.get(
        'disabled_date'
    )

    if disabled_date_str:
        try:
            disabled_filter_date = datetime.strptime(
                disabled_date_str,
                '%Y-%m-%d'
            ).date()
        except ValueError:
            disabled_filter_date = None

    if disabled_filter_date:
        all_disabled_slots = TimeSlot.objects.filter(
            is_active=False,
            date=disabled_filter_date
        ).order_by('date', 'id')
    else:
        all_disabled_slots = TimeSlot.objects.filter(
            is_active=False,
            date__gte=today
        ).order_by('date', 'id')

    disabled_slots_selected_date = time_slots.filter(
        is_active=False
    )

    day_off_dates = set(
        DayOff.objects.filter(
            date__gte=today,
            date__lte=today + timedelta(days=9)
        ).values_list(
            'date',
            flat=True
        )
    )

    return render(request, 'admin_timings.html', {
        'meal_groups': meal_groups,
        'selected_date': selected_date,
        'date_list': date_list,
        'disabled_dates': disabled_dates,
        'all_disabled_slots': all_disabled_slots,
        'disabled_slots_selected_date': disabled_slots_selected_date,
        'disabled_filter_date': disabled_filter_date,
        'is_day_off': is_day_off,
        'day_off_dates': day_off_dates,
    })


@login_required
def toggle_day_off(request, date_str):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        if request.headers.get(
            'x-requested-with'
        ) == 'XMLHttpRequest':
            return JsonResponse(
                {'error': 'Unauthorized'},
                status=403
            )

        return redirect('home')

    try:
        selected_date = datetime.strptime(
            date_str,
            '%Y-%m-%d'
        ).date()

    except ValueError:
        if request.headers.get(
            'x-requested-with'
        ) == 'XMLHttpRequest':
            return JsonResponse(
                {'error': 'Invalid date.'},
                status=400
            )

        return redirect('admin_timings')

    day_off = DayOff.objects.filter(
        date=selected_date
    ).first()

    if day_off:
        day_off.delete()

        TimeSlot.objects.filter(
            date=selected_date
        ).update(is_active=True)

        is_day_off = False
        message = (
            'The day has been reopened. All time slots are active.'
        )

    else:
        DayOff.objects.create(
            date=selected_date
        )

        TimeSlot.objects.filter(
            date=selected_date
        ).update(is_active=False)

        is_day_off = True
        message = (
            'The day has been closed. All time slots are disabled.'
        )

    if request.headers.get(
        'x-requested-with'
    ) == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'is_day_off': is_day_off,
            'date': selected_date.strftime('%Y-%m-%d'),
            'date_formatted': selected_date.strftime('%A, %b %d, %Y'),
            'message': message
        })

    return redirect(
        f"{reverse('admin_timings')}?date={selected_date}"
    )


@login_required
def toggle_timeslot(request, slot_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        if request.headers.get(
            'x-requested-with'
        ) == 'XMLHttpRequest':
            return JsonResponse(
                {'error': 'Unauthorized'},
                status=403
            )

        return redirect('home')

    slot = get_object_or_404(
        TimeSlot,
        id=slot_id
    )

    if DayOff.objects.filter(
        date=slot.date
    ).exists():

        message = (
            'This day is closed. Reopen the day before changing '
            'individual time slots.'
        )

        if request.headers.get(
            'x-requested-with'
        ) == 'XMLHttpRequest':
            return JsonResponse({
                'error': message,
                'success': False,
                'is_day_off': True,
                'slot_id': slot.id,
                'date': slot.date.strftime('%Y-%m-%d')
            }, status=400)

        return redirect(
            f"{reverse('admin_timings')}?date={slot.date}"
        )

    slot.is_active = not slot.is_active
    slot.save()

    if request.headers.get(
        'x-requested-with'
    ) == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'is_active': slot.is_active,
            'slot_id': slot.id,
            'date': slot.date.strftime('%Y-%m-%d'),
            'date_formatted': slot.date.strftime('%A, %b %d, %Y'),
            'meal_category': slot.meal_category,
            'time_label': slot.time_label
        })

    referer = request.META.get(
        'HTTP_REFERER'
    )

    if referer:
        return redirect(referer)

    return redirect(
        f"{reverse('admin_timings')}?date={slot.date}"
    )


@login_required
def delete_timeslot(request, slot_id):
    if (
        getattr(request.user, 'role', None) not in ['staff', 'admin']
        and not request.user.is_superuser
    ):
        return redirect('home')

    slot = get_object_or_404(
        TimeSlot,
        id=slot_id
    )

    slot.delete()

    return redirect('admin_timings')