window.onload = function() {
    const canvas = document.getElementById('canvasOne');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    
    // Set canvas dimensions
    canvas.width = 200;
    canvas.height = 200;
    
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;
    const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    
    const particles = [];
    const numParticles = reducedMotionQuery.matches ? 14 : 30;
    
    // Create particles
    for (let i = 0; i < numParticles; i++) {
        particles.push({
            angle: (Math.PI * 2 / numParticles) * i,
            // Restore the earlier fast orbit feel.
            speed: reducedMotionQuery.matches
                ? 0.010 + Math.random() * 0.006
                : 0.045 + Math.random() * 0.026,
            size: 1 + Math.random() * 2,
            orbitRadius: 20 + Math.random() * 50
        });
    }

    let frameId = null;
    let animationRunning = false;

    function drawFrame() {
        // Clear canvas
        ctx.fillStyle = 'rgba(0, 0, 0, 0.1)';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        
        // Draw particles
        particles.forEach((particle) => {
            // Update angle
            particle.angle += particle.speed;
            
            // Calculate position
            const x = centerX + Math.cos(particle.angle) * particle.orbitRadius;
            const y = centerY + Math.sin(particle.angle) * particle.orbitRadius;
            
            // Draw particle with blue glow
            ctx.beginPath();
            ctx.arc(x, y, particle.size, 0, Math.PI * 2);
            ctx.fillStyle = '#6ea8ff';
            ctx.shadowBlur = 5;
            ctx.shadowColor = '#4a68ff';
            ctx.fill();
            ctx.shadowBlur = 0;
            
            // Draw trail
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.lineTo(
                centerX + Math.cos(particle.angle - 0.1) * particle.orbitRadius,
                centerY + Math.sin(particle.angle - 0.1) * particle.orbitRadius
            );
            ctx.strokeStyle = 'rgba(74, 104, 255, 0.35)';
            ctx.stroke();
        });
        
        // Draw center glow
        const gradient = ctx.createRadialGradient(centerX, centerY, 0, centerX, centerY, 50);
        gradient.addColorStop(0, 'rgba(74, 104, 255, 0.18)');
        gradient.addColorStop(1, 'rgba(0, 0, 0, 0)');
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    function animate() {
        if (!animationRunning) return;
        drawFrame();
        frameId = requestAnimationFrame(animate);
    }

    function stopAnimation() {
        animationRunning = false;
        if (frameId !== null) {
            cancelAnimationFrame(frameId);
            frameId = null;
        }
    }

    function startAnimation() {
        if (animationRunning || reducedMotionQuery.matches || document.hidden) return;
        animationRunning = true;
        animate();
    }

    function handleVisibilityChange() {
        if (document.hidden) {
            stopAnimation();
        } else {
            startAnimation();
        }
    }

    drawFrame();
    startAnimation();

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('beforeunload', function () {
        document.removeEventListener('visibilitychange', handleVisibilityChange);
        stopAnimation();
    });
};
