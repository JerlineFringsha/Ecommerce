from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Product, Cart, CartItem
from .serializers import ProductSerializer, CartSerializer, CartItemSerializer

from django.utils.crypto import get_random_string
from django.contrib.sessions.models import Session

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer


class CartViewSet(viewsets.ModelViewSet):
    queryset = Cart.objects.all()
    serializer_class = CartSerializer

    def get_or_create_cart(self, request):
        """Get or create cart based on session with manual cookie handling"""
        # Try to get session_key from cookie
        session_key = request.COOKIES.get('cart_session_id')
        
        if session_key:
            # Try to find existing cart
            try:
                cart = Cart.objects.get(session_key=session_key)
                return cart, session_key
            except Cart.DoesNotExist:
                pass
        
        # Create new session_key and cart
        session_key = get_random_string(32)
        cart = Cart.objects.create(session_key=session_key)
        
        return cart, session_key

    @action(detail=True, methods=['post'])
    def add_item(self, request, pk=None):
        """Add item to cart"""
        if pk == 'current':
            cart, session_key = self.get_or_create_cart(request)
        else:
            cart = self.get_object()
            session_key = None

        print("=" * 50)
        print(f"REQUEST COOKIES: {request.COOKIES}")
        print(f"Cart Session Key: {session_key}")
        print(f"Cart ID: {cart.id}")
        print(f"Existing items: {list(cart.items.all().values_list('product_id', flat=True))}")
        print("=" * 50)

        product_id = request.data.get('product_id')
        quantity = request.data.get('quantity', 1)

        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)

        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={'quantity': quantity}
        )

        if not created:
            cart_item.quantity += int(quantity)
            cart_item.save()

        print(f"After add - Cart items: {list(cart.items.all().values_list('product_id', flat=True))}")

        serializer = CartSerializer(cart)
        response = Response(serializer.data, status=status.HTTP_200_OK)
        
        # CRITICAL FIX: Set cookie with SameSite=None for cross-origin
        if session_key and pk == 'current':
            response.set_cookie(
                key='cart_session_id',
                value=session_key,
                max_age=1209600,
                httponly=False,  # Changed to False for debugging
                samesite='None',  # CRITICAL for cross-origin
                secure=True,      # Required when SameSite=None
                domain=None       # Let browser handle it
            )
            print(f"Setting cookie: cart_session_id={session_key}")
            
            
            print("=" * 50)
            return response

    def retrieve(self, request, pk=None):
        """Get cart by ID or get/create current session cart"""
        if pk == 'current':
            cart, session_key = self.get_or_create_cart(request)
            serializer = self.get_serializer(cart)
            response = Response(serializer.data)
            
            # Set cookie on retrieve too
            response.set_cookie(
                key='cart_session_id',
                value=session_key,
                max_age=1209600,
                httponly=True,
                samesite='Lax',
                secure=False
            )
            return response
        else:
            try:
                cart = Cart.objects.get(pk=pk)
            except Cart.DoesNotExist:
                return Response({'error': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = self.get_serializer(cart)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def update_item(self, request, pk=None):
        """Update cart item quantity"""
        if pk == 'current':
            cart, session_key = self.get_or_create_cart(request)
        else:
            cart = self.get_object()
            session_key = None

        item_id = request.data.get('item_id')
        quantity = request.data.get('quantity')

        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            if int(quantity) <= 0:
                cart_item.delete()
            else:
                cart_item.quantity = quantity
                cart_item.save()
        except CartItem.DoesNotExist:
            return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = CartSerializer(cart)
        response = Response(serializer.data, status=status.HTTP_200_OK)
        
        if session_key and pk == 'current':
            response.set_cookie(
                key='cart_session_id',
                value=session_key,
                max_age=1209600,
                httponly=True,
                samesite='Lax',
                secure=False
            )
        
        return response

    @action(detail=True, methods=['delete'])
    def remove_item(self, request, pk=None):
        """Remove item from cart"""
        if pk == 'current':
            cart, session_key = self.get_or_create_cart(request)
        else:
            cart = self.get_object()
            session_key = None

        item_id = request.data.get('item_id')

        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.delete()
        except CartItem.DoesNotExist:
            return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = CartSerializer(cart)
        response = Response(serializer.data, status=status.HTTP_200_OK)
        
        if session_key and pk == 'current':
            response.set_cookie(
                key='cart_session_id',
                value=session_key,
                max_age=1209600,
                httponly=True,
                samesite='Lax',
                secure=False
            )
        
        return response

    @action(detail=True, methods=['post'])
    def clear(self, request, pk=None):
        """Clear all items from cart"""
        if pk == 'current':
            cart, session_key = self.get_or_create_cart(request)
        else:
            cart = self.get_object()
            session_key = None

        cart.items.all().delete()
        serializer = CartSerializer(cart)
        response = Response(serializer.data, status=status.HTTP_200_OK)
        
        if session_key and pk == 'current':
            response.set_cookie(
                key='cart_session_id',
                value=session_key,
                max_age=1209600,
                httponly=True,
                samesite='Lax',
                secure=False
            )
        
        return response
    

# class CartViewSet(viewsets.ModelViewSet):
#     queryset = Cart.objects.all()
#     serializer_class = CartSerializer

#     def get_or_create_cart(self, request):
#         """Get or create cart based on session"""
#         if not request.session.session_key:
#             request.session.create()
        
#         session_key = request.session.session_key
        
#         # Force session save to send cookie
#         request.session['initialized'] = True
#         request.session.modified = True
        
#         cart, created = Cart.objects.get_or_create(session_key=session_key)
        
#         # Store cart ID in session for reference
#         request.session['cart_id'] = cart.id
#         request.session.save()
        
#         return cart

#     def retrieve(self, request, pk=None):
#         """Get cart by ID or get/create current session cart"""
#         if pk == 'current':
#             cart = self.get_or_create_cart(request)
#         else:
#             try:
#                 cart = Cart.objects.get(pk=pk)
#             except Cart.DoesNotExist:
#                 return Response({'error': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)
        
#         serializer = self.get_serializer(cart)
#         return Response(serializer.data)

#     @action(detail=True, methods=['post'])
#     def add_item(self, request, pk=None):
#         """Add item to cart"""
        
#         # DEBUG: Print ALL cookie and session info
#         print("=" * 50)
#         print(f"REQUEST COOKIES: {request.COOKIES}")
#         print(f"Has sessionid cookie: {'sessionid' in request.COOKIES}")
#         print(f"Session Key: {request.session.session_key}")
#         print(f"Session exists: {request.session.exists(request.session.session_key) if request.session.session_key else False}")
#         print("=" * 50)
        
#         if pk == 'current':
#             cart = self.get_or_create_cart(request)
#         else:
#             cart = self.get_object()

#         print(f"Cart ID: {cart.id}")
#         print(f"Existing items: {list(cart.items.all().values_list('product_id', flat=True))}")

#         product_id = request.data.get('product_id')
#         quantity = request.data.get('quantity', 1)

#         try:
#             product = Product.objects.get(id=product_id)
#         except Product.DoesNotExist:
#             return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)

#         cart_item, created = CartItem.objects.get_or_create(
#             cart=cart,
#             product=product,
#             defaults={'quantity': quantity}
#         )

#         if not created:
#             cart_item.quantity += int(quantity)
#             cart_item.save()
        
#             # CRITICAL FIX: Force session to save and send cookie
#         request.session['cart_id'] = cart.id  # Store something in session
#         request.session.modified = True        # Mark as modified
#         request.session.save()                 # Explicitly save

#         print(f"After add - Cart items: {list(cart.items.all().values_list('product_id', flat=True))}")

#         serializer = CartSerializer(cart)
#         response = Response(serializer.data, status=status.HTTP_200_OK)
        
#         # DEBUG: Check if response sets cookie
#         print(f"RESPONSE Set-Cookie: {response.get('Set-Cookie', 'NOT SET')}")
#         print("=" * 50)
        
#         return response

#     @action(detail=True, methods=['post'])
#     def update_item(self, request, pk=None):
#         """Update cart item quantity"""
#         if pk == 'current':
#             cart = self.get_or_create_cart(request)
#         else:
#             cart = self.get_object()

#         item_id = request.data.get('item_id')
#         quantity = request.data.get('quantity')

#         try:
#             cart_item = CartItem.objects.get(id=item_id, cart=cart)
#             if int(quantity) <= 0:
#                 cart_item.delete()
#             else:
#                 cart_item.quantity = quantity
#                 cart_item.save()
#         except CartItem.DoesNotExist:
#             return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

#         serializer = CartSerializer(cart)
#         return Response(serializer.data, status=status.HTTP_200_OK)

#     @action(detail=True, methods=['delete'])
#     def remove_item(self, request, pk=None):
#         """Remove item from cart"""
#         if pk == 'current':
#             cart = self.get_or_create_cart(request)
#         else:
#             cart = self.get_object()

#         item_id = request.data.get('item_id')

#         try:
#             cart_item = CartItem.objects.get(id=item_id, cart=cart)
#             cart_item.delete()
#         except CartItem.DoesNotExist:
#             return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

#         serializer = CartSerializer(cart)
#         return Response(serializer.data, status=status.HTTP_200_OK)

#     @action(detail=True, methods=['post'])
#     def clear(self, request, pk=None):
#         """Clear all items from cart"""
#         if pk == 'current':
#             cart = self.get_or_create_cart(request)
#         else:
#             cart = self.get_object()

#         cart.items.all().delete()
#         serializer = CartSerializer(cart)
#         return Response(serializer.data, status=status.HTTP_200_OK)

