import { useState } from "react";
import {
  Send, ShoppingBag, Utensils, Bot, User, MapPin,
  Plus, ArrowLeft, RefreshCw, PackageCheck, XCircle, Trash2
} from "lucide-react";
import "./App.css";

// Local development uses the Vite proxy.
// Production uses the deployed Render backend URL.
const API_BASE_URL = "https://twiggy-genie-backend-4bdo.onrender.com";
const apiUrl = (path) => `${API_BASE_URL}${path}`;

function App() {
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! I'm Twiggy Genie 🍃 Tell me your city, and I'll find restaurants for you."
    }
  ]);

  const [restaurants, setRestaurants] = useState([]);
  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [loading, setLoading] = useState(false);

  const [token, setToken] = useState(
    localStorage.getItem("twiggy_token") || ""
  );

  const [cartItems, setCartItems] = useState([]);
  const [cartMessage, setCartMessage] = useState("");
  const [showCart, setShowCart] = useState(false);

  // Order states
  const [orderPreview, setOrderPreview] = useState(null);
  const [confirmationToken, setConfirmationToken] = useState("");
  const [orderMessage, setOrderMessage] = useState("");
  const [confirmHighValue, setConfirmHighValue] = useState(false);

  // Tracking states
  const [orderId, setOrderId] = useState("");
  const [orderStatus, setOrderStatus] = useState(null);

  const cartTotal = cartItems.reduce(
    (sum, item) =>
      sum + Number(item.unit_price || item.price || 0) *
      Number(item.quantity || 0),
    0
  );

  const searchRestaurants = async (city) => {
    const response = await fetch(
      apiUrl(`/api/restaurants?city=${encodeURIComponent(city)}`)
    );

    if (!response.ok) throw new Error("Restaurant search failed");

    const data = await response.json();
    setRestaurants(data);
    setSelectedRestaurant(null);
    setMenu([]);
    return data;
  };

  const viewMenu = async (restaurant) => {
    try {
      setLoading(true);
      setCartMessage("");

      const response = await fetch(
        apiUrl(`/api/restaurants/${restaurant.id}/menu`)
      );

      if (!response.ok) throw new Error("Menu loading failed");

      const data = await response.json();
      setSelectedRestaurant(data.restaurant);
      setMenu(data.menu);
    } catch (error) {
      setCartMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  const refreshCart = async () => {
    if (!token.trim()) {
      setCartMessage("Please enter your authentication token.");
      return;
    }

    const response = await fetch(apiUrl("/api/cart"), {
      headers: {
        Authorization: `Bearer ${token.trim()}`
      }
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to load cart");
    }

    setCartItems(data.items || []);
    return data;
  };

  // Remove one complete dish line from the active cart.
  const removeCartItem = async (dishId) => {
    if (!token.trim()) {
      setCartMessage("Please enter your authentication token.");
      return;
    }

    try {
      setLoading(true);
      setCartMessage("");

      const response = await fetch(
        apiUrl(`/api/cart/items/${encodeURIComponent(dishId)}`),
        {
          method: "DELETE",
          headers: {
            Authorization: `Bearer ${token.trim()}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to remove item");
      }

      setCartItems(data.items || []);
      setOrderPreview(null);
      setConfirmationToken("");
      setOrderMessage("Cart changed. Preview the order again if needed.");
      setCartMessage(data.message || "Item removed from cart.");
    } catch (error) {
      setCartMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  // Clear every item from the active cart.
  const clearCart = async () => {
    if (!token.trim()) {
      setCartMessage("Please enter your authentication token.");
      return;
    }

    if (!window.confirm("Remove all items from your cart?")) return;

    try {
      setLoading(true);
      setCartMessage("");

      const response = await fetch(apiUrl("/api/cart"), {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token.trim()}`
        }
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to clear cart");
      }

      setCartItems([]);
      setOrderPreview(null);
      setConfirmationToken("");
      setConfirmHighValue(false);
      setOrderMessage("");
      setCartMessage(data.message || "Cart cleared successfully.");
    } catch (error) {
      setCartMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  const addToCart = async (dish) => {
    if (!token.trim()) {
      setCartMessage("Please enter your authentication token first.");
      return;
    }

    try {
      setLoading(true);
      setCartMessage("");
      setOrderPreview(null);
      setConfirmationToken("");

      const response = await fetch(apiUrl("/api/cart/items"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token.trim()}`
        },
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to add item to cart");
      }

      await refreshCart();
      setCartMessage(`${dish.name} added to cart successfully!`);
    } catch (error) {
      setCartMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  // Preview order
  const previewOrder = async () => {
    if (!token.trim()) {
      setOrderMessage("Please enter your authentication token.");
      return;
    }

    try {
      setLoading(true);
      setOrderMessage("");
      setOrderPreview(null);
      setConfirmationToken("");

      const response = await fetch(apiUrl("/api/orders/preview"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token.trim()}`
        },
        body: JSON.stringify({
          confirm_high_value: confirmHighValue
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Order preview failed");
      }

      setOrderPreview(data);
      setConfirmationToken(data.confirmation_token || "");

      setOrderMessage(
        "Order preview generated. Please review your order."
      );
    } catch (error) {
      setOrderMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  // Place order
  const placeOrder = async () => {
    if (!confirmationToken) {
      setOrderMessage("Please preview your order again.");
      return;
    }

    const total = Number(
      orderPreview?.total_amount ??
      orderPreview?.cart_total ??
      orderPreview?.total ??
      0
    );

    if (total > 2000 && !confirmHighValue) {
      setOrderMessage("Please confirm your order above ₹2,000.");
      return;
    }

    // Final confirmation before sending the order to the backend.
    const userConfirmed = window.confirm(
      `Place your order for ₹${total}?`
    );

    if (!userConfirmed) return;

    try {
      setLoading(true);
      setOrderMessage("");

      const response = await fetch(apiUrl("/api/orders/place"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token.trim()}`
        },
        body: JSON.stringify({
          confirmation_token: confirmationToken
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Order placement failed");
      }

      const newOrderId = data.order_id || data.id || "";

      setOrderId(newOrderId);
      setOrderStatus(data);

      setOrderMessage(
        `Order placed successfully! Order ID: ${newOrderId} | Status: ${data.status || "placed"}`
      );

      setOrderPreview(null);
      setConfirmationToken("");
      setConfirmHighValue(false);

      await refreshCart();
    } catch (error) {
      setOrderMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  // Track order
  const trackOrder = async () => {
    if (!orderId.trim()) {
      setOrderMessage("Please enter an order ID.");
      return;
    }

    if (!token.trim()) {
      setOrderMessage("Please enter your authentication token.");
      return;
    }

    try {
      setLoading(true);
      setOrderMessage("");

      const response = await fetch(
        apiUrl(`/api/orders/${encodeURIComponent(orderId.trim())}`),
        {
          headers: {
            Authorization: `Bearer ${token.trim()}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to track order");
      }

      setOrderStatus(data);
      setOrderMessage("Order details loaded successfully.");
    } catch (error) {
      setOrderStatus(null);
      setOrderMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  // Cancel order
  const cancelOrder = async () => {
    if (!orderId.trim()) {
      setOrderMessage("Please enter an order ID.");
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to cancel this order?"
    );

    if (!confirmed) return;

    try {
      setLoading(true);
      setOrderMessage("");

      const response = await fetch(
        apiUrl(`/api/orders/${encodeURIComponent(orderId.trim())}/cancel`),
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token.trim()}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to cancel order");
      }

      setOrderStatus(data);
      setOrderMessage("Order cancelled successfully.");
    } catch (error) {
      setOrderMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  const sendMessage = async () => {
    const userMessage = message.trim();
    if (!userMessage || loading) return;

    if (!token.trim()) {
      setMessages(prev => [
        ...prev,
        { role: "user", text: userMessage },
        {
          role: "assistant",
          text: "Please enter and verify your authentication token before chatting."
        }
      ]);
      setMessage("");
      return;
    }

    // Send previous turns so the agent can handle follow-up questions.
    const history = messages
      .filter(item => item.role === "user" || item.role === "assistant")
      .map(item => ({ role: item.role, content: item.text }));

    setMessages(prev => [...prev, { role: "user", text: userMessage }]);
    setMessage("");
    setLoading(true);

    try {
      const response = await fetch(apiUrl("/api/agent/chat"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token.trim()}`
        },
        body: JSON.stringify({ message: userMessage, history })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "AI agent request failed");
      }

      const toolCalls = Array.isArray(data.tool_calls) ? data.tool_calls : [];

      // Keep restaurant/menu/cart panels in sync with MCP actions.
      let restaurantsFound = restaurants;

      for (const call of toolCalls) {
        if (call.status !== "success") continue;

        if (call.tool === "search_restaurants" && call.arguments?.city) {
          restaurantsFound = await searchRestaurants(call.arguments.city);
        }

        if (call.tool === "get_menu" && call.arguments?.restaurant_id) {
          const restaurant = restaurantsFound.find(
            item => String(item.id) === String(call.arguments.restaurant_id)
          );

          if (restaurant) {
            const menuResponse = await fetch(
              apiUrl(`/api/restaurants/${encodeURIComponent(restaurant.id)}/menu`)
            );

            if (menuResponse.ok) {
              const menuData = await menuResponse.json();
              setSelectedRestaurant(menuData.restaurant);
              setMenu(menuData.menu || []);
            }
          }
        }
      }

      if (toolCalls.some(call =>
        ["add_to_cart", "view_cart", "place_order", "cancel_order"].includes(call.tool)
      )) {
        await refreshCart();
      }

      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: data.reply || "I couldn't generate a response. Please try again.",
          toolCalls
        }
      ]);
    } catch (error) {
      setMessages(prev => [
        ...prev,
        { role: "assistant", text: `Sorry, something went wrong: ${error.message}` }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const previewItems = orderPreview?.items || [];

  const previewTotal = Number(
    orderPreview?.total_amount ??
    orderPreview?.cart_total ??
    orderPreview?.total ??
    cartTotal
  );

  const currentStatus = String(
    orderStatus?.status || ""
  ).toLowerCase();

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">🍃</div>
          <div>
            <h2>Twiggy Genie</h2>
            <span>AI Food Assistant</span>
          </div>
        </div>

        <button
          className="new-chat"
          onClick={() => {
            setMessages([
              {
                role: "assistant",
                text: "Hi! Which city should I search in?"
              }
            ]);
            setRestaurants([]);
            setMenu([]);
            setSelectedRestaurant(null);
          }}
        >
          <Plus size={18} /> New Chat
        </button>

        <div className="sidebar-info">
          <Utensils size={18} />
          <p>Discover restaurants and explore their menus.</p>
        </div>

        <div className="sidebar-bottom">
          <div className="location">
            <MapPin size={17} /> Restaurant search
          </div>
          <strong>Powered by your database</strong>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h3>Food Assistant</h3>
            <span className="online">● Connected to backend API</span>
          </div>

          <button
            className="cart-button"
            onClick={() => {
              setShowCart(!showCart);
              if (!showCart) {
                refreshCart().catch(error =>
                  setCartMessage(error.message)
                );
              }
            }}
          >
            <ShoppingBag size={19} />
            My Cart ({cartItems.reduce(
              (sum, item) => sum + Number(item.quantity || 0), 0
            )})
          </button>
        </header>

        <section className="chat-area">
          <div className="welcome">
            <div className="welcome-icon">
              <Utensils size={27} />
            </div>
            <h1>What are you craving today?</h1>
            <p>Try: Show restaurants in Bengaluru</p>
          </div>

          <div className="token-section">
            <label htmlFor="auth-token">Authentication Token</label>
            <input
              id="auth-token"
              type="password"
              placeholder="Paste your token from Swagger here"
              value={token}
              onChange={e => {
                setToken(e.target.value);
                localStorage.setItem("twiggy_token", e.target.value);
              }}
            />
            <button
              onClick={() =>
                refreshCart()
                  .then(() => setCartMessage("Authentication successful! Cart loaded."))
                  .catch(error => setCartMessage(error.message))
              }
            >
              Verify Token
            </button>
          </div>

          {cartMessage && (
            <p className="cart-message">{cartMessage}</p>
          )}

          {orderMessage && (
            <p className="order-message">{orderMessage}</p>
          )}

          <div className="messages">
            {messages.map((msg, index) => (
              <div className={`message ${msg.role}`} key={index}>
                <div className="avatar">
                  {msg.role === "assistant"
                    ? <Bot size={19} />
                    : <User size={19} />}
                </div>

                <div className="message-content">
                  <div>{msg.text}</div>

                  {msg.toolCalls?.length > 0 && (
                    <div className="tool-calls">
                      <strong>Agent tool calls</strong>
                      {msg.toolCalls.map((call, toolIndex) => (
                        <div className="tool-call" key={toolIndex}>
                          <span>{call.tool}</span>
                          <span className={call.status === "success" ? "tool-success" : "tool-error"}>
                            {call.status === "success" ? "✓ Success" : "✗ Failed"}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {loading && <p className="agent-loading">Genie is thinking...</p>}

            {selectedRestaurant && (
              <div className="menu-section">
                <button
                  className="back-button"
                  onClick={() => {
                    setSelectedRestaurant(null);
                    setMenu([]);
                  }}
                >
                  <ArrowLeft size={16} /> Back to restaurants
                </button>

                <h2>{selectedRestaurant.name} – Menu</h2>
                <p>{menu.length} dishes available</p>

                {menu.map(dish => (
                  <div className="menu-card" key={dish.id}>
                    <div>
                      <h3>{dish.name}</h3>
                      <p>₹{dish.price} · {dish.veg_type}</p>
                      <span>
                        {dish.jain_friendly
                          ? "Jain friendly"
                          : "Not Jain friendly"}
                        {" · "}⭐ {dish.rating}
                      </span>

                      {dish.allergens?.length > 0 && (
                        <p className="allergen">
                          Allergens: {dish.allergens.join(", ")}
                        </p>
                      )}
                    </div>

                    <button
                      className="add-button"
                      disabled={loading}
                      onClick={() => addToCart(dish)}
                    >
                      <Plus size={16} /> Add
                    </button>
                  </div>
                ))}
              </div>
            )}

            {!selectedRestaurant && restaurants.map(restaurant => (
              <div className="restaurant-card" key={restaurant.id}>
                <div>
                  <h3>{restaurant.name}</h3>
                  <p>{restaurant.cuisine} · {restaurant.city}</p>
                  <span>
                    ⭐ {restaurant.rating} ·
                    {restaurant.is_open ? " Open" : " Closed"}
                  </span>
                </div>

                <button
                  className="view-menu-button"
                  disabled={loading || !restaurant.is_open}
                  onClick={() => viewMenu(restaurant)}
                >
                  View Menu
                </button>
              </div>
            ))}
          </div>

          <div className="chat-input-area">
            <div className="input-box">
              <input
                value={message}
                onChange={e => setMessage(e.target.value)}
                onKeyDown={e => e.key === "Enter" && sendMessage()}
                placeholder="Try: Show restaurants in Bengaluru..."
              />
              <button onClick={sendMessage} disabled={loading}>
                <Send size={19} />
              </button>
            </div>
            <p>Restaurant and menu data are retrieved from your database.</p>
          </div>
        </section>

        {showCart && (
          <aside className="cart-panel">
            <div className="cart-heading">
              <h3><ShoppingBag size={20} /> Your Cart</h3>
              <button onClick={() => setShowCart(false)}>×</button>
            </div>

            {cartItems.length === 0 ? (
              <p className="empty-cart">Your cart is empty.</p>
            ) : (
              <>
                {cartItems.map((item, index) => (
                  <div
                    className="cart-item"
                    key={item.dish_id || item.id || index}
                  >
                    <div>
                      <strong>{item.dish_name || item.name}</strong>
                      <span>₹{item.price} each</span>
                    </div>

                    <div className="cart-item-actions">
                      <span>Qty: {item.quantity}</span>
                      <button
                        type="button"
                        className="remove-cart-button"
                        disabled={loading}
                        onClick={() => removeCartItem(item.dish_id)}
                        title="Remove this item"
                        aria-label={`Remove ${item.dish_name || item.name}`}
                      >
                        <Trash2 size={16} /> Remove
                      </button>
                    </div>
                  </div>
                ))}

                <div className="cart-total">
                  <strong>Total</strong>
                  <strong>₹{cartTotal.toFixed(2)}</strong>
                </div>

                <button
                  type="button"
                  className="clear-cart-button"
                  disabled={loading || cartItems.length === 0}
                  onClick={clearCart}
                >
                  <Trash2 size={15} /> Clear Entire Cart
                </button>
              </>
            )}

            <button
              className="view-menu-button"
              onClick={() =>
                refreshCart().catch(error => setCartMessage(error.message))
              }
            >
              <RefreshCw size={15} /> Refresh Cart
            </button>

            <button
              className="view-menu-button"
              disabled={loading || cartItems.length === 0}
              onClick={previewOrder}
            >
              Preview Order
            </button>

            {orderPreview && (
              <div className="order-preview">
                <h3>Order Preview</h3>

                {previewItems.length > 0 ? (
                  previewItems.map((item, index) => (
                    <div className="cart-item" key={item.dish_id || index}>
                      <span>
                        {item.dish_name || item.name} × {item.quantity}
                      </span>
                      <strong>
                        ₹{Number(item.unit_price || item.price || 0) *
                          Number(item.quantity || 1)}
                      </strong>
                    </div>
                  ))
                ) : (
                  <p>Review the total before placing your order.</p>
                )}

                <h3>Total: ₹{previewTotal}</h3>

                {previewTotal > 2000 && (
                  <label>
                    <input
                      type="checkbox"
                      checked={confirmHighValue}
                      onChange={e => {
                        setConfirmHighValue(e.target.checked);
                        // Generate a fresh preview after changing confirmation.
                        setConfirmationToken("");
                        setOrderMessage(
                          "High-value confirmation changed. Click Preview Order again to generate a fresh confirmation token."
                        );
                      }}
                    />
                    I confirm this order above ₹2,000.
                  </label>
                )}

                <button
                  className="view-menu-button"
                  disabled={
                    loading ||
                    !confirmationToken ||
                    (previewTotal > 2000 && !confirmHighValue)
                  }
                  onClick={placeOrder}
                >
                  Confirm and Place Order
                </button>
              </div>
            )}

            {/* Order tracking */}
            <div className="order-tracking">
              <h3>
                <PackageCheck size={18} /> Track Your Order
              </h3>

              <input
                type="text"
                placeholder="Enter your Order ID"
                value={orderId}
                onChange={e => setOrderId(e.target.value)}
              />

              <button
                className="view-menu-button"
                disabled={loading || !orderId.trim()}
                onClick={trackOrder}
              >
                Track Order
              </button>

              {orderStatus && (
                <div className="order-status">
                  <h4>Order Details</h4>

                  <p>
                    <strong>Order ID:</strong>{" "}
                    {orderStatus.order_id || orderStatus.id || orderId}
                  </p>

                  <p>
                    <strong>Status:</strong>{" "}
                    {orderStatus.status || "Unavailable"}
                  </p>

                  <button
                    className="view-menu-button"
                    disabled={
                      loading || currentStatus !== "placed"
                    }
                    onClick={cancelOrder}
                  >
                    <XCircle size={16} /> Cancel Order
                  </button>
                </div>
              )}
            </div>
          </aside>
        )}
      </main>
    </div>
  );
}

export default App;