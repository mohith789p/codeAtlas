import { Link, ArrowRight, AlertCircle } from 'lucide-react';
import { type IndexRepositoryResponse } from '../api/indexing';
import { useUrlIndexing } from '../hooks/useUrlIndexing';

export interface UrlInterfaceProps {
  onIndexed?: (result: IndexRepositoryResponse) => void;
}

export default function UrlInterface({ onIndexed }: UrlInterfaceProps) {
  const { url, errorMessage, isSubmitting, handleInputChange, handleSubmit } =
    useUrlIndexing(onIndexed);

  return (
    <main className="page-container">
      {/* Ambient background glow */}
      <div aria-hidden="true" className="ambient-glow" />

      {/* Content Container */}
      <div className="hero-content">
        {/* Title */}
        <h1 className="hero-title">
          Code<span className="text-primary">Atlas</span>
        </h1>

        {/* Description */}
        <p className="hero-description">
          Explore any GitHub repository through AI-powered conversations and get accurate answers with source-code citations.
        </p>

        {/* Input Form */}
        <form onSubmit={handleSubmit} className="search-form" noValidate>
          <div className={`search-input-wrapper ${errorMessage ? 'has-error' : ''}`}>
            {/* Link/Repository Leading Icon */}
            <div className="search-icon-wrapper">
              <Link size={20} />
            </div>

            {/* URL Input */}
            <input
              type="text"
              value={url}
              onChange={handleInputChange}
              placeholder="Paste your GitHub repository URL (e.g., https://github.com/username/repository)..."
              className="search-input"
            />

            {/* Submit Action Button */}
            <button
              type="submit"
              disabled={!url.trim() || isSubmitting}
              title="Submit repository URL"
              aria-label="Submit repository URL"
              className="submit-btn"
            >
              <ArrowRight size={20} strokeWidth={2.5} />
            </button>
          </div>

          {/* Validation Error Message */}
          {errorMessage && (
            <div className="error-text">
              <AlertCircle size={16} />
              <span>{errorMessage}</span>
            </div>
          )}
        </form>
      </div>
    </main>
  );
}
