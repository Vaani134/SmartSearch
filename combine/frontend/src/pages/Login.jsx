import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { startAuthentication } from '@simplewebauthn/browser'
import api from '../api/axios'
import toast from 'react-hot-toast'

const Login = () => {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [loading, setLoading] = useState(false)
  const [passkeyLoading, setPasskeyLoading] = useState(false)
  const { login, checkAuth } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      await login(email, password, remember)
      toast.success('Login successful')
      navigate('/')
    } catch (error) {
      toast.error(error.response?.data?.error || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  const handlePasskeyLogin = async () => {
    if (!email.trim()) {
      toast.error('Enter your email first')
      return
    }
    if (!window.PublicKeyCredential) {
      toast.error('Your browser does not support passkeys')
      return
    }

    setPasskeyLoading(true)
    try {
      // Step 1: get challenge from server
      const { data: options } = await api.post('/passkeys/login/begin', { email })

      // Step 2: browser prompts user for biometric / device auth
      const credential = await startAuthentication(options)

      // Step 3: verify on server
      await api.post('/passkeys/login/complete', { credential })

      // Step 4: refresh auth context
      await checkAuth()
      toast.success('Passkey login successful')
      navigate('/')
    } catch (error) {
      if (error.response) {
        toast.error(error.response.data?.error || 'Passkey login failed')
      } else if (error.name === 'NotAllowedError') {
        toast.error('Passkey login cancelled')
      } else {
        toast.error(error.message || 'Passkey login failed')
      }
    } finally {
      setPasskeyLoading(false)
    }
  }

  return (
    <div className="flex items-center justify-center min-h-[80vh]">
      <div className="card w-full max-w-md">
        <h2 className="text-2xl font-bold mb-6 text-center">Login</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-field"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-2">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
              required
            />
          </div>
          <div className="flex items-center">
            <input
              type="checkbox"
              id="remember"
              checked={remember}
              onChange={(e) => setRemember(e.target.checked)}
              className="mr-2"
            />
            <label htmlFor="remember" className="text-sm">Remember me</label>
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? 'Logging in...' : 'Login'}
          </button>
        </form>

        {/* Divider */}
        <div className="flex items-center gap-3 my-5">
          <div className="flex-1 h-px bg-gray-700" />
          <span className="text-xs text-gray-500">or</span>
          <div className="flex-1 h-px bg-gray-700" />
        </div>

        {/* Passkey login */}
        <button
          onClick={handlePasskeyLogin}
          disabled={passkeyLoading || !window.PublicKeyCredential}
          className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg border border-gray-600 bg-gray-800 hover:bg-gray-700 transition-colors text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {passkeyLoading ? (
            <>
              <span className="animate-spin rounded-full h-4 w-4 border-b-2 border-white" />
              Waiting for passkey...
            </>
          ) : (
            <>
              <span className="text-lg">🔑</span>
              Sign in with Passkey
            </>
          )}
        </button>
        {!window.PublicKeyCredential && (
          <p className="text-xs text-red-400 text-center mt-2">Passkeys not supported in this browser</p>
        )}

        <p className="mt-5 text-center text-sm text-gray-400">
          Don't have an account? <Link to="/register" className="text-blue-500 hover:underline">Register</Link>
        </p>
        <p className="mt-2 text-center text-xs text-gray-500">
          Default: admin@example.com / admin123
        </p>
      </div>
    </div>
  )
}

export default Login
