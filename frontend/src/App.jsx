
import { useEffect, useState } from 'react'
import {
  ShoppingBag, MessageCircle, Utensils, Clock3, MapPin,
  Send, Plus, Sparkles, User, Bot, ShoppingCart,
  LogOut, LoaderCircle, Settings, Save, ArrowLeft
} from 'lucide-react'
import './App.css'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8080'

function App() {
  const [token, setToken] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loginLoading, setLoginLoading] = useState(false)
  const [authMode, setAuthMode] = useState('login')
  const [signupLoading, setSignupLoading] = useState(false)

  const [signupForm, setSignupForm] = useState({
    name: '',
    email: '',
    password: '',
    city: 'Hyderabad',
    diet: 'veg',
    budget: 500,
  })

  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [cart, setCart] = useState([])
  const [cartTotal, setCartTotal] = useState(0)
  const [totalItems, setTotalItems] = useState(0)
  const [messages, setMessages] = useState([])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [activePage, setActivePage] = useState('chat')

  const [profileLoading, setProfileLoading] = useState(false)
  const [profileSaving, setProfileSaving] = useState(false)
  const [credentialsSaving, setCredentialsSaving] = useState(false)

  const [profileForm, setProfileForm] = useState({
    name: '',
    email: '',
    diet: 'veg',
    allergens: '',
    city: '',
    budget: 500,
    address: '',
    latitude: '',
    longitude: '',
  })

  const [credentialsForm, setCredentialsForm] = useState({
    current_password: '',
    new_email: '',
    new_password: '',
  })

  const authHeaders = {
    Authorization: `Bearer ${token}`,
    Accept: 'application/json',
  }

  const getErrorMessage = (data, fallback) => {
    if (typeof data?.detail === 'string') return data.detail
    if (Array.isArray(data?.detail)) {
      return data.detail.map(item => item.msg).join(', ')
    }
    return fallback
  }

  const loadCart = async () => {
    if (!token) return

    try {
      const response = await fetch(`${API}/api/cart/`, {
        headers: authHeaders,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(getErrorMessage(data, 'Unable to load your cart.'))
      }

      setCart(data.items || [])
      setCartTotal(Number(data.total_amount || 0))
      setTotalItems(Number(data.total_items || 0))
    } catch (err) {
      setError(err.message)
    }
  }

  const loadProfile = async () => {
    if (!token) return

    setProfileLoading(true)
    setError('')
    setSuccess('')

    try {
      const response = await fetch(`${API}/api/auth/profile`, {
        headers: authHeaders,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(getErrorMessage(data, 'Unable to load profile.'))
      }

      setProfileForm({
        name: data.name || '',
        email: data.email || '',
        diet: data.diet || 'veg',
        allergens: Array.isArray(data.allergens)
          ? data.allergens.join(', ')
          : '',
        city: data.city || '',
        budget: Number(data.budget || 500),
        address: data.address || '',
        latitude: data.latitude ?? '',
        longitude: data.longitude ?? '',
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setProfileLoading(false)
    }
  }

  useEffect(() => {
    if (token) {
      loadCart()
    }
  }, [token])

  const login = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    setLoginLoading(true)

    try {
      const form = new URLSearchParams()
      form.append('username', email.trim())
      form.append('password', password)

      const response = await fetch(`${API}/api/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          Accept: 'application/json',
        },
        body: form,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(getErrorMessage(data, 'Login failed.'))
      }

      setToken(data.access_token)
      setEmail('')
      setPassword('')
      setActivePage('chat')
      setError('')
      setSuccess('')

      setMessages([
        {
          role: 'assistant',
          text: "Hello! I'm Twiggy Genie, your personal food ordering assistant. 🍽️\n\nTell me what you're craving today. I can discover restaurants, check menus and help you place an order.",
        },
      ])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoginLoading(false)
    }
  }

  const signup = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    setSignupLoading(true)

    try {
      const payload = {
        ...signupForm,
        name: signupForm.name.trim(),
        email: signupForm.email.trim(),
        city: signupForm.city.trim(),
        budget: Number(signupForm.budget),
      }

      if (!payload.name || !payload.city) {
        throw new Error('Name and city are required.')
      }

      if (payload.password.length < 8) {
        throw new Error('Password must contain at least 8 characters.')
      }

      if (!Number.isFinite(payload.budget) || payload.budget <= 0) {
        throw new Error('Enter a valid budget greater than zero.')
      }

      const response = await fetch(`${API}/api/auth/signup`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to create your account.')
        )
      }

      setEmail(payload.email)
      setPassword('')
      setSignupForm({
        name: '',
        email: '',
        password: '',
        city: 'Hyderabad',
        diet: 'veg',
        budget: 500,
      })

      setAuthMode('login')
      setSuccess('Account created successfully! Please sign in.')
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setSignupLoading(false)
    }
  }

  const sendMessage = async (text = message) => {
    const cleanMessage = text.trim()

    if (!cleanMessage || !token || loading) return

    setMessages(current => [
      ...current,
      { role: 'user', text: cleanMessage },
    ])

    setMessage('')
    setLoading(true)
    setError('')

    try {
      const response = await fetch(`${API}/api/genie/chat`, {
        method: 'POST',
        headers: {
          ...authHeaders,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: cleanMessage,
          history: messages.map(item => ({
            role: item.role,
            content: item.text,
          })),
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(getErrorMessage(data, 'Genie request failed.'))
      }

      let resultText = data.assistant || 'Here is your result.'

      if (data.tool_result) {
        resultText += '\n\n' + JSON.stringify(data.tool_result, null, 2)
      }

      setMessages(current => [
        ...current,
        {
          role: 'assistant',
          text: resultText,
          toolTrace: data.tool_trace || [],
        },
      ])

      await loadCart()
    } catch (err) {
      setError(err.message)
      setMessages(current => [
        ...current,
        {
          role: 'assistant',
          text: `Sorry, I couldn't complete that request: ${err.message}`,
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  const saveProfile = async (event) => {
    event.preventDefault()
    setProfileSaving(true)
    setError('')
    setSuccess('')

    try {
      const payload = {
        name: profileForm.name.trim(),
        diet: profileForm.diet,
        allergens: profileForm.allergens
          .split(',')
          .map(item => item.trim())
          .filter(Boolean),
        city: profileForm.city.trim(),
        budget: Number(profileForm.budget),
        address: profileForm.address.trim() || null,
        latitude: profileForm.latitude === ''
          ? null
          : Number(profileForm.latitude),
        longitude: profileForm.longitude === ''
          ? null
          : Number(profileForm.longitude),
      }

      if (!payload.name || !payload.city) {
        throw new Error('Name and city are required.')
      }

      if (!Number.isFinite(payload.budget) || payload.budget <= 0) {
        throw new Error('Enter a valid budget greater than zero.')
      }

      const response = await fetch(`${API}/api/auth/profile`, {
        method: 'PATCH',
        headers: {
          ...authHeaders,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to update profile.')
        )
      }

      setSuccess('Profile details updated successfully.')
    } catch (err) {
      setError(err.message)
    } finally {
      setProfileSaving(false)
    }
  }

  const updateCredentials = async (event) => {
    event.preventDefault()
    setCredentialsSaving(true)
    setError('')
    setSuccess('')

    try {
      if (!credentialsForm.current_password) {
        throw new Error('Enter your current password.')
      }

      if (
        !credentialsForm.new_email.trim() &&
        !credentialsForm.new_password
      ) {
        throw new Error('Enter a new email address or password.')
      }

      const payload = {
        current_password: credentialsForm.current_password,
      }

      if (credentialsForm.new_email.trim()) {
        payload.new_email = credentialsForm.new_email.trim()
      }

      if (credentialsForm.new_password) {
        payload.new_password = credentialsForm.new_password
      }

      const response = await fetch(`${API}/api/auth/credentials`, {
        method: 'PATCH',
        headers: {
          ...authHeaders,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to update credentials.')
        )
      }

      if (data.email) {
        setProfileForm(current => ({
          ...current,
          email: data.email,
        }))
      }

      setCredentialsForm({
        current_password: '',
        new_email: '',
        new_password: '',
      })

      setSuccess('Account credentials updated successfully.')
    } catch (err) {
      setError(err.message)
    } finally {
      setCredentialsSaving(false)
    }
  }

  const openSettings = async () => {
    setActivePage('settings')
    await loadProfile()
  }

  const logout = () => {
    setToken('')
    setCart([])
    setCartTotal(0)
    setTotalItems(0)
    setMessages([])
    setMessage('')
    setError('')
    setSuccess('')
    setActivePage('chat')
    setAuthMode('login')

    setProfileForm({
      name: '',
      email: '',
      diet: 'veg',
      allergens: '',
      city: '',
      budget: 500,
      address: '',
      latitude: '',
      longitude: '',
    })

    setCredentialsForm({
      current_password: '',
      new_email: '',
      new_password: '',
    })
  }

  const updateProfileField = (field, value) => {
    setProfileForm(current => ({
      ...current,
      [field]: value,
    }))
  }

  const inputStyle = {
    width: '100%',
    padding: '12px 13px',
    marginTop: 7,
    border: '1px solid #e2e2e2',
    borderRadius: 9,
    outline: 'none',
    background: '#fff',
    color: '#333',
    fontSize: 14,
    boxSizing: 'border-box',
  }

  const fieldStyle = {
    display: 'block',
    marginBottom: 18,
    color: '#444',
    fontSize: 13,
    fontWeight: 600,
  }

  if (!token) {
    const isSignup = authMode === 'signup'

    return (
      <div className="app-shell">
        <main
          className="main-area"
          style={{
            display: 'grid',
            placeItems: 'center',
            minHeight: '100vh',
            padding: 24,
            boxSizing: 'border-box',
          }}
        >
          <form
            onSubmit={isSignup ? signup : login}
            style={{
              width: '100%',
              maxWidth: 430,
              padding: 32,
              background: 'white',
              borderRadius: 18,
              boxShadow: '0 10px 40px rgba(0,0,0,.08)',
              boxSizing: 'border-box',
            }}
          >
            <div className="brand" style={{ marginBottom: 30 }}>
              <div className="brand-icon">T</div>
              <div>
                <h2>twiggy</h2>
                <span>GENIE FOOD ASSISTANT</span>
              </div>
            </div>

            <h2 style={{ marginBottom: 8 }}>
              {isSignup ? 'Create your account' : 'Welcome back'}
            </h2>

            <p style={{ marginBottom: 24, color: '#777', fontSize: 14 }}>
              {isSignup
                ? 'Join Twiggy Genie and discover your next favourite meal.'
                : 'Sign in to continue to Twiggy Genie.'}
            </p>

            {isSignup && (
              <>
                <label style={fieldStyle}>
                  Full name
                  <input
                    type="text"
                    required
                    minLength={2}
                    maxLength={120}
                    value={signupForm.name}
                    onChange={e => setSignupForm(current => ({
                      ...current,
                      name: e.target.value,
                    }))}
                    placeholder="Enter your full name"
                    style={inputStyle}
                  />
                </label>
              </>
            )}

            <label style={fieldStyle}>
              Email address
              <input
                type="email"
                required
                value={isSignup ? signupForm.email : email}
                onChange={e => {
                  if (isSignup) {
                    setSignupForm(current => ({
                      ...current,
                      email: e.target.value,
                    }))
                  } else {
                    setEmail(e.target.value)
                  }
                }}
                placeholder="Enter your email"
                style={inputStyle}
                autoComplete="email"
              />
            </label>

            <label style={fieldStyle}>
              Password
              <input
                type="password"
                required
                minLength={isSignup ? 8 : undefined}
                maxLength={128}
                value={isSignup ? signupForm.password : password}
                onChange={e => {
                  if (isSignup) {
                    setSignupForm(current => ({
                      ...current,
                      password: e.target.value,
                    }))
                  } else {
                    setPassword(e.target.value)
                  }
                }}
                placeholder={isSignup
                  ? 'Create a password (minimum 8 characters)'
                  : 'Enter your password'}
                style={inputStyle}
                autoComplete={isSignup ? 'new-password' : 'current-password'}
              />
            </label>

            {isSignup && (
              <>
                <label style={fieldStyle}>
                  City
                  <input
                    type="text"
                    required
                    maxLength={100}
                    value={signupForm.city}
                    onChange={e => setSignupForm(current => ({
                      ...current,
                      city: e.target.value,
                    }))}
                    placeholder="Enter your city"
                    style={inputStyle}
                  />
                </label>

                <label style={fieldStyle}>
                  Dietary preference
                  <select
                    value={signupForm.diet}
                    onChange={e => setSignupForm(current => ({
                      ...current,
                      diet: e.target.value,
                    }))}
                    style={inputStyle}
                  >
                    <option value="veg">Vegetarian</option>
                    <option value="jain">Jain</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="nonveg">Non-vegetarian</option>
                  </select>
                </label>

                <label style={fieldStyle}>
                  Food budget (₹)
                  <input
                    type="number"
                    required
                    min="1"
                    step="0.01"
                    value={signupForm.budget}
                    onChange={e => setSignupForm(current => ({
                      ...current,
                      budget: e.target.value,
                    }))}
                    placeholder="Enter your food budget"
                    style={inputStyle}
                  />
                </label>
              </>
            )}

            {error && (
              <p style={{
                color: '#dc2626',
                background: '#fff1f0',
                padding: 11,
                borderRadius: 8,
                marginBottom: 15,
                fontSize: 13,
              }}>
                {error}
              </p>
            )}

            {success && (
              <p style={{
                color: '#16835d',
                background: '#ecfdf3',
                padding: 11,
                borderRadius: 8,
                marginBottom: 15,
                fontSize: 13,
              }}>
                {success}
              </p>
            )}

            <button
              type="submit"
              disabled={loginLoading || signupLoading}
              style={{
                width: '100%',
                padding: 14,
                border: 0,
                borderRadius: 9,
                background: '#f36b35',
                color: 'white',
                cursor: 'pointer',
                fontWeight: 600,
                fontSize: 14,
                opacity: loginLoading || signupLoading ? 0.7 : 1,
              }}
            >
              {isSignup
                ? signupLoading
                  ? 'Creating account...'
                  : 'Create account'
                : loginLoading
                  ? 'Signing in...'
                  : 'Sign in'}
            </button>

            <p style={{
              textAlign: 'center',
              marginTop: 22,
              fontSize: 14,
              color: '#777',
            }}>
              {isSignup
                ? 'Already have an account? '
                : "Don't have an account? "}

              <button
                type="button"
                disabled={loginLoading || signupLoading}
                onClick={() => {
                  setAuthMode(isSignup ? 'login' : 'signup')
                  setError('')
                  setSuccess('')
                }}
                style={{
                  border: 0,
                  background: 'transparent',
                  color: '#f36b35',
                  fontWeight: 700,
                  cursor: 'pointer',
                  fontSize: 14,
                }}
              >
                {isSignup ? 'Sign in' : 'Create account'}
              </button>
            </p>
          </form>
        </main>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">T</div>
          <div>
            <h2>twiggy</h2>
            <span>GENIE FOOD ASSISTANT</span>
          </div>
        </div>

        <button
          className="new-chat"
          onClick={() => {
            setActivePage('chat')
            setMessages([
              {
                role: 'assistant',
                text: "Hello! What would you like to eat today? 🍽️",
              },
            ])
          }}
        >
          <Plus size={18} /> New conversation
        </button>

        <div className="nav-section">
          <span className="nav-label">WORKSPACE</span>

          <button
            className={`nav-item ${activePage === 'chat' ? 'active' : ''}`}
            onClick={() => setActivePage('chat')}
          >
            <MessageCircle size={18} /> Genie Chat
          </button>

          <button
            className="nav-item"
            onClick={() => {
              setActivePage('chat')
              sendMessage('Show restaurants')
            }}
          >
            <Utensils size={18} /> Discover restaurants
          </button>

          <button
            className="nav-item"
            onClick={() => {
              setActivePage('chat')
              sendMessage('Show my orders')
            }}
          >
            <ShoppingBag size={18} /> My orders
          </button>

          <span className="nav-label" style={{ marginTop: 25 }}>
            ACCOUNT
          </span>

          <button
            className={`nav-item ${activePage === 'settings' ? 'active' : ''}`}
            onClick={openSettings}
          >
            <Settings size={18} /> Profile Settings
          </button>
        </div>

        <div className="sidebar-bottom">
          <div className="profile">
            <div className="avatar"><User size={18} /></div>
            <div>
              <strong>{profileForm.name || 'My account'}</strong>
              <span>Signed in</span>
            </div>
            <button
              className="icon-button"
              onClick={logout}
              title="Logout"
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>
            <h3>
              {activePage === 'settings' ? 'Profile Settings' : 'Genie Chat'}
            </h3>
            <span>
              <span className="online-dot" /> Connected to Twiggy API
            </span>
          </div>

          <div className="topbar-actions">
            {activePage === 'settings' && (
              <button
                className="icon-button"
                onClick={() => setActivePage('chat')}
                title="Back to chat"
              >
                <ArrowLeft size={19} />
              </button>
            )}
            <button className="icon-button" onClick={loadCart} title="Refresh cart">
              <Clock3 size={19} />
            </button>
            <button className="icon-button" onClick={logout} title="Logout">
              <LogOut size={19} />
            </button>
          </div>
        </header>

        {activePage === 'settings' ? (
          <div style={{
            padding: 28,
            height: 'calc(100vh - 85px)',
            overflowY: 'auto',
            boxSizing: 'border-box',
          }}>
            {profileLoading ? (
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: 10,
                padding: 30,
                color: '#777',
              }}>
                <LoaderCircle className="spin" size={20} />
                Loading your profile...
              </div>
            ) : (
              <div style={{ maxWidth: 850, margin: '0 auto' }}>
                <div style={{ marginBottom: 25 }}>
                  <h2 style={{ marginBottom: 7 }}>Account settings</h2>
                  <p style={{ color: '#777', fontSize: 14 }}>
                    Manage your personal information, food preferences and account security.
                  </p>
                </div>

                {error && (
                  <div style={{
                    padding: 13,
                    background: '#fff1f0',
                    color: '#c62828',
                    borderRadius: 9,
                    marginBottom: 18,
                    fontSize: 14,
                  }}>
                    {error}
                  </div>
                )}

                {success && (
                  <div style={{
                    padding: 13,
                    background: '#ecfdf3',
                    color: '#16835d',
                    borderRadius: 9,
                    marginBottom: 18,
                    fontSize: 14,
                  }}>
                    {success}
                  </div>
                )}

                <form
                  onSubmit={saveProfile}
                  style={{
                    background: '#fff',
                    padding: 25,
                    borderRadius: 14,
                    border: '1px solid #eee',
                    marginBottom: 22,
                  }}
                >
                  <h3 style={{ marginBottom: 22 }}>Personal information</h3>

                  <div style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))',
                    gap: '0 20px',
                  }}>
                    <label style={fieldStyle}>
                      Full name
                      <input
                        style={inputStyle}
                        value={profileForm.name}
                        onChange={e => updateProfileField('name', e.target.value)}
                        required
                      />
                    </label>

                    <label style={fieldStyle}>
                      Email address
                      <input
                        style={{ ...inputStyle, background: '#f8f8f8' }}
                        value={profileForm.email}
                        readOnly
                      />
                      <small style={{ color: '#888', fontWeight: 400 }}>
                        Change your email in Account security below.
                      </small>
                    </label>

                    <label style={fieldStyle}>
                      City
                      <input
                        style={inputStyle}
                        value={profileForm.city}
                        onChange={e => updateProfileField('city', e.target.value)}
                        required
                      />
                    </label>

                    <label style={fieldStyle}>
                      Food budget (₹)
                      <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        style={inputStyle}
                        value={profileForm.budget}
                        onChange={e => updateProfileField('budget', e.target.value)}
                        required
                      />
                    </label>
                  </div>

                  <label style={fieldStyle}>
                    Delivery address
                    <textarea
                      style={{ ...inputStyle, minHeight: 85, resize: 'vertical' }}
                      value={profileForm.address}
                      onChange={e => updateProfileField('address', e.target.value)}
                      placeholder="Enter your delivery address"
                    />
                  </label>

                  <div style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                    gap: 20,
                  }}>
                    <label style={fieldStyle}>
                      Latitude (optional)
                      <input
                        type="number"
                        step="any"
                        style={inputStyle}
                        value={profileForm.latitude}
                        onChange={e => updateProfileField('latitude', e.target.value)}
                      />
                    </label>

                    <label style={fieldStyle}>
                      Longitude (optional)
                      <input
                        type="number"
                        step="any"
                        style={inputStyle}
                        value={profileForm.longitude}
                        onChange={e => updateProfileField('longitude', e.target.value)}
                      />
                    </label>
                  </div>

                  <button
                    type="submit"
                    disabled={profileSaving}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 9,
                      padding: '12px 20px',
                      background: '#f36b35',
                      color: '#fff',
                      border: 0,
                      borderRadius: 9,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {profileSaving
                      ? <LoaderCircle size={17} className="spin" />
                      : <Save size={17} />}
                    {profileSaving ? 'Saving...' : 'Save profile'}
                  </button>
                </form>

                <form
                  onSubmit={saveProfile}
                  style={{
                    background: '#fff',
                    padding: 25,
                    borderRadius: 14,
                    border: '1px solid #eee',
                    marginBottom: 22,
                  }}
                >
                  <h3 style={{ marginBottom: 22 }}>Food preferences</h3>

                  <label style={fieldStyle}>
                    Dietary preference
                    <select
                      style={inputStyle}
                      value={profileForm.diet}
                      onChange={e => updateProfileField('diet', e.target.value)}
                    >
                      <option value="veg">Vegetarian</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-vegetarian</option>
                    </select>
                  </label>

                  <label style={fieldStyle}>
                    Allergens
                    <input
                      style={inputStyle}
                      value={profileForm.allergens}
                      onChange={e => updateProfileField('allergens', e.target.value)}
                      placeholder="Example: peanuts, dairy, gluten"
                    />
                    <small style={{ color: '#888', fontWeight: 400 }}>
                      Separate multiple allergens with commas.
                    </small>
                  </label>

                  <button
                    type="submit"
                    disabled={profileSaving}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 9,
                      padding: '12px 20px',
                      background: '#f36b35',
                      color: '#fff',
                      border: 0,
                      borderRadius: 9,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {profileSaving
                      ? <LoaderCircle size={17} className="spin" />
                      : <Save size={17} />}
                    {profileSaving ? 'Saving...' : 'Save preferences'}
                  </button>
                </form>

                <form
                  onSubmit={updateCredentials}
                  style={{
                    background: '#fff',
                    padding: 25,
                    borderRadius: 14,
                    border: '1px solid #eee',
                    marginBottom: 25,
                  }}
                >
                  <h3 style={{ marginBottom: 8 }}>Account security</h3>
                  <p style={{
                    color: '#888',
                    fontSize: 13,
                    marginBottom: 22,
                  }}>
                    Verify your current password before changing your email or password.
                  </p>

                  <label style={fieldStyle}>
                    Current password
                    <input
                      type="password"
                      autoComplete="current-password"
                      style={inputStyle}
                      value={credentialsForm.current_password}
                      onChange={e => setCredentialsForm(current => ({
                        ...current,
                        current_password: e.target.value,
                      }))}
                      required
                    />
                  </label>

                  <label style={fieldStyle}>
                    New email address
                    <input
                      type="email"
                      autoComplete="email"
                      style={inputStyle}
                      value={credentialsForm.new_email}
                      onChange={e => setCredentialsForm(current => ({
                        ...current,
                        new_email: e.target.value,
                      }))}
                      placeholder="Enter your new email (optional)"
                    />
                  </label>

                  <label style={fieldStyle}>
                    New password
                    <input
                      type="password"
                      autoComplete="new-password"
                      minLength={8}
                      style={inputStyle}
                      value={credentialsForm.new_password}
                      onChange={e => setCredentialsForm(current => ({
                        ...current,
                        new_password: e.target.value,
                      }))}
                      placeholder="Enter your new password (optional)"
                    />
                    <small style={{ color: '#888', fontWeight: 400 }}>
                      Minimum 8 characters.
                    </small>
                  </label>

                  <button
                    type="submit"
                    disabled={credentialsSaving}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 9,
                      padding: '12px 20px',
                      background: '#f36b35',
                      color: '#fff',
                      border: 0,
                      borderRadius: 9,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {credentialsSaving
                      ? <LoaderCircle size={17} className="spin" />
                      : <Save size={17} />}
                    {credentialsSaving ? 'Updating...' : 'Update credentials'}
                  </button>
                </form>
              </div>
            )}
          </div>
        ) : (
          <div className="workspace">
            <section className="chat-panel">
              <div className="chat-heading">
                <div className="genie-avatar"><Sparkles size={22} /></div>
                <div>
                  <h2>Your food genie</h2>
                  <p>Discover, decide and order — all through conversation.</p>
                </div>
              </div>

              <div className="messages">
                {messages.map((item, index) => (
                  <div className={`message-row ${item.role}`} key={index}>
                    <div className="message-avatar">
                      {item.role === 'assistant'
                        ? <Bot size={18} />
                        : <User size={18} />}
                    </div>
                    <div className="message-content">
                      <span className="message-name">
                        {item.role === 'assistant' ? 'Twiggy Genie' : 'You'}
                      </span>
                      <div className="message-bubble">{item.text}</div>

                      {item.toolTrace?.map((trace, i) => (
                        <small key={i} style={{
                          display: 'block',
                          marginTop: 8,
                          color: '#16835d',
                        }}>
                          ✓ Tool executed: {trace.tool}
                        </small>
                      ))}
                    </div>
                  </div>
                ))}

                {loading && (
                  <div className="message-row assistant">
                    <div className="message-avatar"><Bot size={18} /></div>
                    <div className="message-content">
                      <span className="message-name">Twiggy Genie</span>
                      <div className="message-bubble">
                        <LoaderCircle size={16} className="spin" />
                        {' '}Working on your request...
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="suggestions">
                <span>TRY ASKING</span>
                <div className="suggestion-list">
                  {[
                    'Find vegetarian restaurants',
                    'Show restaurants',
                    'View my cart',
                  ].map(item => (
                    <button
                      key={item}
                      onClick={() => sendMessage(item)}
                      disabled={loading}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              <div className="composer">
                <input
                  value={message}
                  onChange={event => setMessage(event.target.value)}
                  onKeyDown={event => {
                    if (event.key === 'Enter') sendMessage()
                  }}
                  placeholder="Ask Genie anything about food..."
                  disabled={loading}
                />
                <button
                  onClick={() => sendMessage()}
                  aria-label="Send message"
                  disabled={loading || !message.trim()}
                >
                  <Send size={19} />
                </button>
              </div>

              {error && (
                <p style={{ color: '#dc2626', padding: '8px 12px' }}>
                  {error}
                </p>
              )}

              <p className="composer-note">
                <Sparkles size={12} /> Powered by Twiggy Genie
              </p>
            </section>

            <aside className="cart-panel">
              <div className="cart-heading">
                <div>
                  <h3><ShoppingCart size={19} /> Your cart</h3>
                  <span>{totalItems} items</span>
                </div>
                <ShoppingBag size={20} />
              </div>

              {cart.length === 0 ? (
                <div className="empty-cart">
                  <div className="empty-cart-icon">
                    <ShoppingBag size={27} />
                  </div>
                  <h4>Your cart is empty</h4>
                  <p>Discover delicious food and add your favourites here.</p>
                </div>
              ) : (
                <div className="cart-items">
                  {cart.map(item => (
                    <div className="cart-item" key={item.dish_id}>
                      <div>
                        <strong>{item.dish_name}</strong>
                        <span>₹{Number(item.unit_price).toFixed(2)} each</span>
                        <div className="quantity-controls">
                          <span>Qty: {item.quantity}</span>
                        </div>
                      </div>
                      <strong>
                        ₹{Number(item.item_total).toFixed(2)}
                      </strong>
                    </div>
                  ))}
                </div>
              )}

              <div className="cart-summary">
                <div>
                  <span>Subtotal</span>
                  <strong>₹{cartTotal.toFixed(2)}</strong>
                </div>
                <div>
                  <span>Delivery fee</span>
                  <strong>Calculated at checkout</strong>
                </div>
                <div className="total-row">
                  <span>Total</span>
                  <strong>₹{cartTotal.toFixed(2)}</strong>
                </div>
                <button
                  className="checkout-button"
                  disabled={cart.length === 0 || loading}
                  onClick={() => sendMessage('Preview order')}
                >
                  Review order <ShoppingBag size={17} />
                </button>
                <p>
                  <MapPin size={13} /> Delivery location will be confirmed at checkout.
                </p>
              </div>
            </aside>
          </div>
        )}
      </main>
    </div>
  )
}

export default App
