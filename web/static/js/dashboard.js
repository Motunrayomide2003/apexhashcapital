document.addEventListener('DOMContentLoaded', function() {
    // User avatar dropdown
    const avatar = document.getElementById('user-avatar');
    const dropdown = document.getElementById('dropdown-menu');
    
    if (avatar && dropdown) {
        avatar.addEventListener('click', function() {
            dropdown.classList.toggle('show');
        });
        
        // Close dropdown when clicking outside
        window.addEventListener('click', function(e) {
            if (!avatar.contains(e.target) && !dropdown.contains(e.target)) {
                dropdown.classList.remove('show');
            }
        });
    }
    
    // Action buttons that require funding
    const actionButtons = [
        'account-settings',
        'withdraw-earnings',
        'investment-history'
    ];
    
    actionButtons.forEach(id => {
        const button = document.getElementById(id);
        if (button) {
            button.addEventListener('click', function(e) {
                e.preventDefault();
                showActionModal('Action Required', 'Kindly fund your wallet first to use this feature.');
            });
        }
    });
    
    // Investment and mining buttons
    const investButtons = document.querySelectorAll('.btn-invest');
    const mineButtons = document.querySelectorAll('.btn-mine');
    
    investButtons.forEach(button => {
        button.addEventListener('click', function() {
            const plan = this.getAttribute('data-plan');
            showActionModal('Investment Required', `To invest in the ${plan} plan, please fund your wallet first.`);
        });
    });
    
    mineButtons.forEach(button => {
        button.addEventListener('click', function() {
            const plan = this.getAttribute('data-plan');
            showActionModal('Mining Required', `To start ${plan} mining, please fund your wallet first.`);
        });
    });
    
    // Modal functionality
    const modal = document.getElementById('action-modal');
    const modalTitle = document.getElementById('modal-title');
    const modalMessage = document.getElementById('modal-message');
    const closeModal = document.querySelector('.close');
    const closeModalBtn = document.querySelector('.close-modal');
    
    function showActionModal(title, message) {
        modalTitle.textContent = title;
        modalMessage.textContent = message;
        modal.style.display = 'block';
    }
    
    if (closeModal) {
        closeModal.addEventListener('click', function() {
            modal.style.display = 'none';
        });
    }
    
    if (closeModalBtn) {
        closeModalBtn.addEventListener('click', function() {
            modal.style.display = 'none';
        });
    }
    
    if (modal) {
        window.addEventListener('click', function(e) {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    }
    
    // Simulate chart animations
    const chartLines = document.querySelectorAll('.chart-line');
    chartLines.forEach(line => {
        setInterval(() => {
            line.style.transform = 'translateX(0)';
            setTimeout(() => {
                line.style.transform = 'translateX(100%)';
            }, 100);
        }, 3000);
    });
});