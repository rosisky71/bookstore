//get cart item count
function getCartItemCount() {
    fetch('/cart/cart-item-count')
        .then(response => response.json())
        .then(data => {
            // localStorage.setItem('cartTotal', data.total_cart_items || 0);

            document.querySelector('.cart-item-count').textContent = data.total_cart_items || 0;
        })
        .catch(error => console.error('Error fetching cart item count:', error));
}

// maintain cart item count when navigating back to the page using the back button or forward button
window.addEventListener('pageshow', (event) => {
    getCartItemCount();
});


//call getCartItemCount on page load to initialize the cart item count in the navbar
document.addEventListener('DOMContentLoaded', () => {
    getCartItemCount();

    //add to cart but prevent default form submission
    document.querySelectorAll('.add-to-cart').forEach(form => {
        form.addEventListener('submit', function (event) {
            event.preventDefault();

            fetch(form.action, {
                method: 'POST',
                body: new FormData(form)
            })
                .then(response => {
                    if (response.ok) {
                        getCartItemCount();

                    }
                })
                .catch(error => console.error('Error adding item to cart:', error));


            // this.preventDefault();


        });
    });

    document.querySelectorAll('.add-reduce-cart').forEach(form => {
        form.addEventListener('submit', (event) => {
            event.preventDefault();
            //clicked button
            const button = event.submitter;
            const quantity = form.querySelector('.quantity');
            if (!button || !button.dataset.action) return;

            const url = button.dataset.action;
            const formData = new FormData(form);
            fetch(url, {
                method: 'POST',
                body: formData
            })
                .then(response => response.json())
                .then(data => {
                    if (data.message) {
                        //if button is add, increase quantity by 1, if button is reduce, decrease quantity by 1

                        getCartItemCount();
                        console.log(quantity.value);
                        if (button.classList[2] === 'add') {
                            quantity.value = parseInt(quantity.value) + 1;
                        } else {
                            quantity.value = parseInt(quantity.value) - 1;
                        }
                        // location.reload();
                    } else {
                        console.error('Error updating cart item:', data.message);
                    }
                })
                .catch(error => {
                    console.error('Error updating cart item:', error);
                });
        });

    });



});

