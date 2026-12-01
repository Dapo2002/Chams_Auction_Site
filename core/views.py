from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Asset, Bid
from decimal import Decimal, InvalidOperation
from django.contrib.auth import login
from .forms import CustomUserCreationForm

def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # Auto-log them in after registering
            return redirect('auction_list')
    else:
        form = CustomUserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def auction_list(request):
  now = timezone.now()
  active_assets = Asset.objects.filter(
      is_active=True, end_time__gt=now
  ).order_by('end_time')
  closed_assets = Asset.objects.filter(is_active=True, end_time__lte=now)

  return render(
      request,
      'core/auction_list.html',
      {'active_assets': active_assets, 'closed_assets': closed_assets},
  )


@login_required
def auction_detail(request, uuid):
    asset = get_object_or_404(Asset, uuid=uuid)
    bids = asset.bids.all().order_by('-amount')

    if request.method == 'POST':
        if asset.is_closed:
            messages.error(request, 'This auction has ended.')
            return redirect('auction_detail', uuid=uuid)

        raw_amount = request.POST.get('amount', '').strip()
        try:
            amount = Decimal(raw_amount)
        except (InvalidOperation, TypeError):
            messages.error(request, 'Please enter a valid numeric bid amount.')
            return redirect('auction_detail', uuid=uuid)

            # Dynamic validation based on Open vs Blind auction switch
        if asset.show_bids:
            min_required = asset.current_highest_bid + asset.min_increment
            if amount < min_required:
                messages.error(
                    request,
                    f'Bid must be at least in increments of ₦{asset.min_increment:,.2f}'
                )
                return redirect('auction_detail', uuid=asset.uuid)
        else:
            if amount < asset.starting_price:
                messages.error(
                    request,
                    f'Your bid must be at least the starting price (₦{asset.starting_price:,.2f}).'
                )
                return redirect('auction_detail', uuid=uuid)

        try:
            Bid.objects.create(asset=asset, user=request.user, amount=amount)
            messages.success(request, 'Bid placed successfully!')
        except ValidationError as e:
            for err in e.messages:
                messages.error(request, err)

        return redirect('auction_detail', uuid=uuid)

    return render(
        request,
        'core/auction_detail.html',
        {'asset': asset, 'bids': bids},
    )