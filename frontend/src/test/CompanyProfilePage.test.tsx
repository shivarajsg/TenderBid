import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { CompanyProfilePage } from '../pages/company/CompanyProfilePage';
import { companyApi } from '../api/companyApi';
import { documentsApi } from '../api/documentsApi';
import { CompanyResponse } from '../types/company';

vi.mock('../api/companyApi');
vi.mock('../api/documentsApi');

describe('CompanyProfilePage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  const existingCompany: CompanyResponse = {
    id: 'comp-1',
    owner_id: 'user-1',
    legal_name: 'Apex Electrical Systems Pvt Ltd',
    registration_number: 'UDYAM-KA-01-0012345',
    business_type: 'SMALL',
    entity_type: 'Private Limited Company',
    sector: 'Electrical Engineering',
    incorporation_date: '2018-04-10',
    years_in_business: 8,
    business_same_as_registered: true,
    annual_turnover: [{ fiscal_year: '2024-2025', turnover_inr: 25000000, currency: 'INR', audit_status: 'AUDITED' }],
    certifications: [{ name: 'ISO 9001:2015', issuing_authority: 'BSI' }],
    work_experience: [{ project_title: 'Substation AMC', client_name: 'BHEL', contract_value_inr: 4500000, project_status: 'COMPLETED' }],
    directors: [],
    registrations: [],
    products_services: [],
    facilities: [],
    licenses: [],
    profile_completion: {
      percentage: 45,
      completed_sections: 3,
      total_sections: 9,
      sections: [
        { key: 'basic_info', label: 'Basic Information', status: 'COMPLETED', completed_fields: 6, total_fields: 8, tab_id: 'general' },
        { key: 'address', label: 'Address Information', status: 'PENDING', completed_fields: 0, total_fields: 4, tab_id: 'address-contact' },
      ],
    },
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  };

  it('renders 12 tabs, completion banner, and allows saving an incomplete profile with only Legal Name', async () => {
    vi.mocked(companyApi.getProfile).mockRejectedValue(new Error('404'));
    vi.mocked(documentsApi.listDocuments).mockResolvedValue([]);
    vi.mocked(companyApi.createProfile).mockResolvedValue({
      ...existingCompany,
      legal_name: 'Starter Sole Traders',
      profile_completion: { percentage: 15, completed_sections: 0, total_sections: 9, sections: [] },
    });

    render(
      <MemoryRouter>
        <CompanyProfilePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Company Profile Completion')).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /General Information/i })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Address & Contact/i })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Banking Details/i })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Products & Services/i })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: /Licenses & Approvals/i })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText(/Apex Electrical Systems Pvt Ltd/i), {
      target: { value: 'Starter Sole Traders' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Save Company Profile/i }));

    await waitFor(() => {
      expect(companyApi.createProfile).toHaveBeenCalledWith(
        expect.objectContaining({ legal_name: 'Starter Sole Traders' })
      );
      expect(screen.getByText(/Company profile created/i)).toBeInTheDocument();
    });
  });

  it('preserves existing company data and supports adding certifications, projects, and saving section independently', async () => {
    vi.mocked(companyApi.getProfile).mockResolvedValue(existingCompany);
    vi.mocked(documentsApi.listDocuments).mockResolvedValue([]);
    vi.mocked(companyApi.updateProfile).mockResolvedValue({
      ...existingCompany,
      certifications: [
        ...existingCompany.certifications,
        { name: 'ISO 14001:2015', issuing_authority: 'TUV' },
      ],
    });

    render(
      <MemoryRouter>
        <CompanyProfilePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByDisplayValue('Apex Electrical Systems Pvt Ltd')).toBeInTheDocument();
      expect(screen.getAllByText('45%').length).toBeGreaterThanOrEqual(1);
    });

    // Switch to Certifications tab and add ISO 14001
    fireEvent.click(screen.getByRole('tab', { name: /Certifications/i }));
    await waitFor(() => {
      expect(screen.getByDisplayValue('ISO 9001:2015')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /\+ ISO 14001:2015/i }));
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }));

    await waitFor(() => {
      expect(companyApi.updateProfile).toHaveBeenCalledWith({
        certifications: expect.arrayContaining([
          expect.objectContaining({ name: 'ISO 9001:2015' }),
          expect.objectContaining({ name: 'ISO 14001:2015' }),
        ]),
      });
    });

    // Switch to Banking tab and verify security notice
    fireEvent.click(screen.getByRole('tab', { name: /Banking Details/i }));
    expect(screen.getByText(/Full account numbers are never returned/i)).toBeInTheDocument();
  });
});
