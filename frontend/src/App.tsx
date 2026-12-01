import { Route, Routes } from 'react-router-dom'
import NewPatientPage from './pages/NewPatientPage'
import PatientDetailPage from './pages/PatientDetailPage'

export default function App() {
  return (
    <main>
      <Routes>
        <Route path="/" element={<NewPatientPage />} />
        <Route path="/patients/:id" element={<PatientDetailPage />} />
        <Route path="*" element={<p>Page not found</p>} />
      </Routes>
    </main>
  )
}
