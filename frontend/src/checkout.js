import { api } from "./api.js";

const SCRIPT = "https://checkout.razorpay.com/v1/checkout.js";

function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT;
    script.onload = resolve;
    script.onerror = () => {
      script.remove();
      reject(new Error("Could not load the payment window. Check your connection."));
    };
    document.body.appendChild(script);
  });
}

/** Open Razorpay Checkout; resolves with the verified booking. */
export async function pay(bookingId, checkout, user) {
  await loadRazorpay();
  return new Promise((resolve, reject) => {
    const widget = new window.Razorpay({
      ...checkout,
      prefill: { name: user.name, email: user.email },
      timeout: 600,
      handler: (result) =>
        api(`/bookings/${bookingId}/verify/`, { method: "POST", body: result }).then(resolve, reject),
      modal: {
        ondismiss: () =>
          reject(new Error("Payment not completed. Your seat is held for 15 minutes; you can try again.")),
      },
    });
    widget.open();
  });
}
